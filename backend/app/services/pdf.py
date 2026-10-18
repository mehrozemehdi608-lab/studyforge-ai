"""Bounded extraction in a minimal interpreter, independent of the ASGI entrypoint."""
import errno
import importlib.util
import json
import logging
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from fastapi import HTTPException
from .pdf_core import PdfFailure, extract_pages, PUBLIC_MAX_PDF_BYTES

log = logging.getLogger(__name__)
WORKER = Path(__file__).with_name('pdf_worker.py')


def failure(status, code, detail):
    # Never log uploaded text, raw exceptions, paths, or environment values.
    log.warning('pdf_processing_failure code=%s status=%s', code, status)
    return HTTPException(status, detail, headers={'X-StudyForge-Error-Code': code})


def extract(data, page_limit=200, char_limit=2_000_000):
    try:
        return extract_pages(data, page_limit, char_limit)
    except PdfFailure as error:
        raise HTTPException(error.status_code, error.detail) from None


def bounded_extract(data, timeout=10):
    """Public admission is serialized by the database lease, not a warm-process lock.

    A fresh interpreter avoids multiprocessing.spawn re-importing a serverless web
    entrypoint. PDF bytes and extracted text travel only through anonymous pipes.
    """
    if len(data) > PUBLIC_MAX_PDF_BYTES:
        raise failure(413, 'pdf_size', 'PDF exceeds the 4 MB upload limit.')
    if not data.startswith(b'%PDF-'):
        raise failure(415, 'pdf_signature', 'This file does not contain a valid PDF signature.')
    started = time.monotonic()
    child = None
    try:
        spec = importlib.util.find_spec('pymupdf')
        if not spec or not spec.origin or not WORKER.is_file():
            raise failure(500, 'pdf_worker_setup', 'PDF worker is unavailable. Contact the demo maintainer.')
        package_root = str(Path(spec.origin).parent.parent)
        allowed = {'SYSTEMROOT', 'WINDIR', 'PATH', 'PATHEXT', 'LD_LIBRARY_PATH',
                   'DYLD_LIBRARY_PATH', 'LANG', 'LC_ALL', 'TMP', 'TEMP', 'TMPDIR'}
        environment = {key: value for key, value in os.environ.items() if key.upper() in allowed}
        child = subprocess.Popen(
            [sys.executable, '-I', '-u', str(WORKER), package_root],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env=environment,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
        )
        try:
            output, _ = child.communicate(input=data, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise failure(408, 'pdf_timeout', 'PDF processing timed out. Try a smaller text-based PDF.') from None
        if child.returncode:
            if child.returncode in (-getattr(signal, 'SIGKILL', 9), -getattr(signal, 'SIGXCPU', 24)):
                raise failure(503, 'pdf_resource', 'PDF processing capacity reached. Try a smaller file later.')
            raise failure(500, 'pdf_worker_exit', 'PDF worker stopped unexpectedly. Contact the demo maintainer.')
        try:
            if len(output) > 1_000_000:
                raise ValueError()
            result = json.loads(output)
            if not isinstance(result, dict):
                raise ValueError()
            if 'status' in result:
                status, detail = result.get('status'), result.get('detail')
                if type(status) is not int or status not in (413, 415, 422, 500, 503) or not isinstance(detail, str) or len(detail) > 200:
                    raise ValueError()
                raise failure(status, 'pdf_worker_validation' if status < 500 else 'pdf_worker_capacity' if status == 503 else 'pdf_worker_setup', detail)
            pages = result.get('pages')
            if not isinstance(pages, list) or not 1 <= len(pages) <= 20 or any(not isinstance(page, str) for page in pages):
                raise ValueError()
            if len('\n\n'.join(pages).strip()) < 40 or len('\n\n'.join(pages)) > 100_000:
                raise ValueError()
        except (ValueError, TypeError, UnicodeError):
            raise failure(500, 'pdf_worker_protocol', 'PDF worker returned an invalid result. Contact the demo maintainer.') from None
        log.info('pdf_processing_success pages=%s elapsed_ms=%s', len(pages), round((time.monotonic() - started) * 1000))
        return pages
    except (OSError, MemoryError) as error:
        resource_error = isinstance(error, MemoryError) or error.errno in (errno.ENOMEM, errno.EMFILE, errno.ENFILE, errno.EAGAIN)
        if resource_error:
            raise failure(503, 'pdf_host_capacity', 'PDF processing capacity reached. Try a smaller file later.') from None
        raise failure(500, 'pdf_worker_setup', 'PDF worker could not start. Contact the demo maintainer.') from None
    finally:
        if child is not None:
            if child.poll() is None:
                child.kill()
                try:
                    child.communicate(timeout=2)
                except subprocess.TimeoutExpired:
                    log.error('pdf_processing_failure code=pdf_worker_cleanup status=500')
            for stream in (child.stdin, child.stdout):
                if stream is not None:
                    stream.close()
