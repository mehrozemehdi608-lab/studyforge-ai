"""PDF rules shared by local extraction and the isolated hosted worker.

This module deliberately has no web application or database imports.
"""
# Public files plus multipart metadata must fit below Vercel's 4.5 MB body cap.
PUBLIC_MAX_PDF_BYTES = 4 * 1024**2
PUBLIC_MULTIPART_MAX_BYTES = PUBLIC_MAX_PDF_BYTES + 64 * 1024


class PdfFailure(Exception):
    def __init__(self, status_code, detail):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def extract_pages(data, page_limit=200, char_limit=2_000_000):
    import pymupdf
    if not data.startswith(b'%PDF-'):
        raise PdfFailure(415, 'This file does not contain a valid PDF signature.')
    try:
        with pymupdf.open(stream=data, filetype='pdf') as pdf:
            if pdf.needs_pass:
                raise PdfFailure(422, 'Password-protected PDFs are not supported.')
            if len(pdf) > page_limit:
                raise PdfFailure(422, f'PDF exceeds the {page_limit} page limit.')
            pages, characters = [], 0
            for page in pdf:
                text = page.get_text('text', sort=True)
                characters += len(text) + (2 if pages else 0)
                if characters > char_limit:
                    raise PdfFailure(413, f'Extracted text exceeds the {char_limit:,} character limit.')
                pages.append(text)
    except PdfFailure:
        raise
    except MemoryError:
        raise PdfFailure(503, 'PDF processing capacity reached. Try a smaller file later.')
    except Exception:
        raise PdfFailure(422, 'Unable to read this PDF. It may be damaged or unreadable.')
    if len('\n\n'.join(pages).strip()) < 40:
        raise PdfFailure(422, 'No usable text found. Scanned PDFs need OCR; upload a text-based PDF.')
    return pages
