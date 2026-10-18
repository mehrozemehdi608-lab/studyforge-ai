"""Real multipart byte boundaries, including transport framing and streamed bodies."""
import asyncio
import pymupdf
import pytest
from test_app import client
from test_public_demo import visitors
from app.services.pdf import bounded_extract
from app.services.pdf_core import PUBLIC_MAX_PDF_BYTES, PUBLIC_MULTIPART_MAX_BYTES
from app.services.public_demo import PublicDemoMiddleware
import app.routers.api as routes


def sized_pdf(size):
    # An uncompressed, unused PDF stream provides deterministic size without
    # inflating extracted text or relying on damaged/trailing-byte PDF recovery.
    with pymupdf.open() as document:
        document.new_page().insert_text((50, 50),
            'Gravity is attraction between bodies with mass.\nVelocity is the rate of change of displacement.')
        stream = document.get_new_xref()
        document.update_object(stream, '<<>>')
        padding = size - 2000
        for _ in range(5):
            document.update_stream(stream, b'P' * padding, compress=False)
            data = document.tobytes(deflate=False, garbage=0)
            if len(data) == size:
                return data
            padding += size - len(data)
    raise AssertionError('Unable to construct exact-size PDF fixture')


@pytest.mark.parametrize('size', [2 * 1024**2 + 1, PUBLIC_MAX_PDF_BYTES - 1, PUBLIC_MAX_PDF_BYTES],
                         ids=['above-old-limit', 'one-byte-under', 'exact-limit'])
def test_valid_pdf_boundary_through_real_worker_and_multipart(visitors, monkeypatch, size):
    a, _ = visitors
    monkeypatch.setattr(routes, 'bounded_extract', bounded_extract)
    data = sized_pdf(size)
    response = a.post('/api/documents', files={'file': ('boundary.pdf', data, 'application/pdf')})
    assert response.status_code == 201, response.text
    assert 'Gravity' in response.json()['text']
    assert len(response.json()['pages']) == 1
    assert len(response.request.content) > size
    assert len(response.request.content) < PUBLIC_MULTIPART_MAX_BYTES < 4_500_000


def test_one_byte_over_pdf_limit_rejected_before_processing(visitors, monkeypatch):
    def unexpected(data):
        pytest.fail('Oversized input reached the PDF worker')
    monkeypatch.setattr(routes, 'bounded_extract', unexpected)
    response = visitors[0].post('/api/documents', files={
        'file': ('oversize.pdf', sized_pdf(PUBLIC_MAX_PDF_BYTES + 1), 'application/pdf')})
    assert len(response.request.content) < PUBLIC_MULTIPART_MAX_BYTES
    assert response.status_code == 413 and '4 MB' in response.json()['detail']


def multipart_at_size(data, total):
    boundary = b'studyforge-boundary-test'
    first = b'--' + boundary + b'\r\nContent-Disposition: form-data; name="file"; filename="notes.pdf"\r\nContent-Type: application/pdf\r\n\r\n'
    field = b'\r\n--' + boundary + b'\r\nContent-Disposition: form-data; name="padding"\r\n\r\n'
    end = b'\r\n--' + boundary + b'--\r\n'
    padding = total - len(first) - len(data) - len(field) - len(end)
    assert padding >= 0
    body = first + data + field + b'x' * padding + end
    assert len(body) == total
    return body, {'Content-Type': 'multipart/form-data; boundary=' + boundary.decode()}


@pytest.mark.parametrize('excess,status', [(0, 201), (1, 413)], ids=['exact-envelope', 'one-byte-over-envelope'])
def test_multipart_overhead_is_counted(visitors, monkeypatch, excess, status):
    monkeypatch.setattr(routes, 'bounded_extract', bounded_extract)
    body, headers = multipart_at_size(sized_pdf(PUBLIC_MAX_PDF_BYTES), PUBLIC_MULTIPART_MAX_BYTES + excess)
    response = visitors[0].post('/api/documents', content=body, headers=headers)
    assert response.status_code == status, response.text
    if excess:
        assert 'Request exceeds' in response.json()['detail']


@pytest.mark.parametrize('excess', [0, 1])
def test_streamed_body_without_content_length_cannot_bypass_envelope(visitors, excess):
    observed = []
    async def downstream(scope, receive, send):
        message = await receive()
        observed.append(len(message['body']))
        await send({'type':'http.response.start', 'status':204, 'headers':[]})
        await send({'type':'http.response.body', 'body':b''})
    async def scenario():
        # Four chunks, deliberately no Content-Length header.
        total = PUBLIC_MULTIPART_MAX_BYTES + excess
        sizes = [1024**2] * 3 + [total - 3 * 1024**2]
        chunks = iter([{'type':'http.request', 'body':b'x' * size, 'more_body':i < 3}
                       for i, size in enumerate(sizes)])
        messages = []
        async def receive(): return next(chunks)
        async def send(message): messages.append(message)
        scope = {'type':'http', 'method':'POST', 'path':'/api/documents', 'headers':[],
                 'scheme':'http', 'server':('testserver', 80), 'query_string':b''}
        await PublicDemoMiddleware(downstream)(scope, receive, send)
        assert messages[0]['status'] == (413 if excess else 204)
        assert observed == ([] if excess else [PUBLIC_MULTIPART_MAX_BYTES])
    asyncio.run(scenario())
