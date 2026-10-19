"""Bounded PDF extraction; hosted uploads run in a disposable child process."""
import multiprocessing
import threading
import pymupdf
from fastapi import HTTPException


def extract(data, page_limit=200, char_limit=2_000_000):
    if not data.startswith(b'%PDF-'):
        raise HTTPException(415, 'This file does not contain a valid PDF signature.')
    try:
        with pymupdf.open(stream=data, filetype='pdf') as pdf:
            if pdf.needs_pass:
                raise HTTPException(422, 'Password-protected PDFs are not supported.')
            if len(pdf) > page_limit:
                raise HTTPException(422, f'PDF exceeds the {page_limit} page limit.')
            pages, characters = [], 0
            for page in pdf:
                text = page.get_text('text', sort=True)
                characters += len(text) + (2 if pages else 0)
                if characters > char_limit:
                    raise HTTPException(413, f'Extracted text exceeds the {char_limit:,} character limit.')
                pages.append(text)
    except HTTPException:
        raise
    except MemoryError:
        raise HTTPException(503, 'PDF processing capacity reached. Try a smaller file later.')
    except Exception:
        raise HTTPException(422, 'Unable to read this PDF. It may be damaged or unreadable.')
    if len('\n\n'.join(pages).strip()) < 40:
        raise HTTPException(422, 'No usable text found. Scanned PDFs need OCR; upload a text-based PDF.')
    return pages


def _worker(connection, data):
    try:
        try:
            import resource
            resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
            resource.setrlimit(resource.RLIMIT_AS, (256 * 1024**2, 256 * 1024**2))
        except ImportError:
            pass  # Windows: parent still enforces hard wall timeout.
        connection.send(('ok', extract(data, 20, 100_000)))
    except HTTPException as error:
        connection.send(('error', error.status_code, error.detail))
    except BaseException:
        try:
            connection.send(('error', 503, 'PDF processing could not finish within available resources.'))
        except BaseException:
            pass
    finally:
        connection.close()


_parser = threading.BoundedSemaphore(1)


def bounded_extract(data, timeout=10):
    if not _parser.acquire(blocking=False):
        raise HTTPException(503, 'PDF processing is busy. Retry shortly.')
    try:
        return _bounded_extract(data, timeout)
    finally:
        _parser.release()


def _bounded_extract(data, timeout=10):
    context = multiprocessing.get_context('spawn')
    receive, send = context.Pipe(duplex=False)
    child = context.Process(target=_worker, args=(send, data), daemon=True)
    try:
        child.start(); send.close()
        if not receive.poll(timeout):
            raise HTTPException(408, 'PDF processing timed out. Try a smaller text-based PDF.')
        try:
            result = receive.recv()
        except EOFError:
            raise HTTPException(503, 'PDF processing capacity reached. Try a smaller file later.')
        if result[0] == 'error':
            raise HTTPException(result[1], result[2])
        return result[1]
    finally:
        receive.close(); send.close()
        if child.pid:
            if child.is_alive(): child.terminate()
            child.join(timeout=1)
            if child.is_alive(): child.kill(); child.join(timeout=1)
