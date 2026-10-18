"""Regression coverage for hosted extraction without serverless main-module bootstrap."""
from concurrent.futures import ThreadPoolExecutor
import asyncio
import errno
import json
import os
from pathlib import Path
import subprocess
import sys
import threading

import pymupdf
import pytest
from fastapi import HTTPException
from test_app import client, pdf_bytes
from test_public_demo import visitors, upload, quiz, complete
from app.services import pdf
from app.services import public_demo as public
import app.routers.api as routes

TEXT = 'Gravity is the attraction between bodies with mass.\nVelocity is the rate of change of displacement.'


def test_parallel_and_repeated_minimal_workers_do_not_leave_busy_state():
    data = pdf_bytes(TEXT)
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(pdf.bounded_extract, [data] * 3))
    assert all('Gravity' in result[0] for result in results)
    assert pdf.bounded_extract(data) == results[0]


def test_real_worker_multiple_pages_and_encrypted_pdf():
    with pymupdf.open() as document:
        for text in TEXT.splitlines():
            document.new_page().insert_text((50, 50), text)
        data = document.tobytes()
        encrypted = document.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw='test-only', user_pw='test-only')
    pages = pdf.bounded_extract(data)
    assert len(pages) == 2 and 'Gravity' in pages[0] and 'Velocity' in pages[1]
    with pytest.raises(HTTPException) as error:
        pdf.bounded_extract(encrypted)
    assert error.value.status_code == 422 and 'Password' in error.value.detail


@pytest.mark.parametrize('data,status', [(b'not pdf', 415), (b'%PDF-1.7 broken', 422),
    (b'%PDF-' + b'x' * (4 * 1024**2), 413), (pdf_bytes(''), 422)],
    ids=['signature', 'malformed', 'oversize', 'scanned'])
def test_real_worker_rejects_invalid_input(data, status):
    with pytest.raises(HTTPException) as error:
        pdf.bounded_extract(data)
    assert error.value.status_code == status


def test_real_worker_page_limit():
    with pymupdf.open() as document:
        for _ in range(21):
            document.new_page()
        data = document.tobytes()
    with pytest.raises(HTTPException) as error:
        pdf.bounded_extract(data)
    assert error.value.status_code == 422 and '20 page' in error.value.detail


def test_real_worker_character_limit():
    with pymupdf.open() as document:
        for _ in range(20):
            page = document.new_page(width=1000, height=2000)
            page.insert_textbox(page.rect, ('word ' * 1100), fontsize=8)
        data = document.tobytes(deflate=True)
    with pytest.raises(HTTPException) as error:
        pdf.bounded_extract(data)
    assert error.value.status_code == 413 and '100,000' in error.value.detail


class FakeChild:
    def __init__(self, output=b'', code=0, timeout=False):
        self.output, self.returncode, self.timeout = output, code, timeout
        self.stdin = self.stdout = None
        self.killed = self.reaped = False

    def communicate(self, **kwargs):
        if self.timeout and not self.killed:
            raise subprocess.TimeoutExpired('worker', 10)
        self.reaped = True
        return self.output, None

    def poll(self):
        return None if self.timeout and not self.killed else self.returncode

    def kill(self):
        self.killed = True
        self.returncode = -9


@pytest.mark.parametrize('output,code,status,diagnostic', [
    (b'not JSON', 0, 500, 'pdf_worker_protocol'),
    (b'{"pages":[123]}', 0, 500, 'pdf_worker_protocol'),
    (b'{"pages":[]}', 0, 500, 'pdf_worker_protocol'),
    (b'{"status":200,"detail":"invalid"}', 0, 500, 'pdf_worker_protocol'),
    (b'', 1, 500, 'pdf_worker_exit'), (b'', -11, 500, 'pdf_worker_exit'),
    (b'', -9, 503, 'pdf_resource'),
    (json.dumps({'status':503,'detail':'PDF processing capacity reached.'}).encode(), 0, 503, 'pdf_worker_capacity'),
    (json.dumps({'status':500,'detail':'PDF worker could not initialize.'}).encode(), 0, 500, 'pdf_worker_setup'),
])
def test_worker_failures_are_not_misreported_as_busy(monkeypatch, output, code, status, diagnostic):
    monkeypatch.setattr(pdf.subprocess, 'Popen', lambda *args, **kwargs: FakeChild(output, code))
    with pytest.raises(HTTPException) as error:
        pdf.bounded_extract(b'%PDF-')
    assert error.value.status_code == status
    assert error.value.headers['X-StudyForge-Error-Code'] == diagnostic
    assert 'busy' not in error.value.detail.lower()


@pytest.mark.parametrize('number,status', [(errno.ENOENT, 500), (errno.ENOMEM, 503), (errno.EAGAIN, 503)])
def test_startup_failure_is_sanitized(monkeypatch, caplog, number, status):
    def fail(*args, **kwargs):
        raise OSError(number, 'private filesystem and credentials must stay hidden')
    monkeypatch.setattr(pdf.subprocess, 'Popen', fail)
    with pytest.raises(HTTPException) as error:
        pdf.bounded_extract(b'%PDF-')
    assert error.value.status_code == status
    assert 'private' not in error.value.detail and 'credentials' not in caplog.text


def test_timed_out_worker_is_killed_and_reaped(monkeypatch):
    child = FakeChild(timeout=True)
    monkeypatch.setattr(pdf.subprocess, 'Popen', lambda *args, **kwargs: child)
    with pytest.raises(HTTPException) as error:
        pdf.bounded_extract(b'%PDF-')
    assert error.value.status_code == 408
    assert child.killed and child.reaped


def test_request_cancellation_waits_for_parser_cleanup_before_releasing_admission(monkeypatch):
    async def scenario():
        loop = asyncio.get_running_loop()
        entered, finish = asyncio.Event(), threading.Event()
        def paused(data):
            loop.call_soon_threadsafe(entered.set)
            assert finish.wait(5)
            return [TEXT]
        monkeypatch.setattr(routes, 'bounded_extract', paused)
        task = asyncio.create_task(routes.extract_public_pdf(b'%PDF-'))
        try:
            await asyncio.wait_for(entered.wait(), 2)
            task.cancel()
            await asyncio.sleep(0)
            assert not task.done()
        finally:
            finish.set()
        with pytest.raises(asyncio.CancelledError):
            await task
    asyncio.run(scenario())


def test_worker_environment_does_not_inherit_application_secrets(monkeypatch):
    monkeypatch.setenv('DATABASE_URL', 'synthetic-private-dsn')
    monkeypatch.setenv('NEBIUS_API_KEY', 'synthetic-private-key')
    seen = {}
    def start(*args, **kwargs):
        seen.update(kwargs)
        return FakeChild(json.dumps({'pages':[TEXT]}).encode())
    monkeypatch.setattr(pdf.subprocess, 'Popen', start)
    assert pdf.bounded_extract(b'%PDF-') == [TEXT]
    assert 'DATABASE_URL' not in seen['env'] and 'NEBIUS_API_KEY' not in seen['env']


def test_worker_never_reimports_parent_asgi_bootstrap(tmp_path):
    """Old spawn re-executes the importing main file; a standalone worker must not."""
    source = Path(__file__).resolve().parents[1]
    data_path = tmp_path / 'notes.pdf'
    data_path.write_bytes(pdf_bytes(TEXT))
    marker = tmp_path / 'bootstrap-reimported'
    script = tmp_path / 'serverless_entry.py'
    script.write_text(f'''import sys
from pathlib import Path
if __name__ != '__main__':
    Path({str(marker)!r}).write_text('unexpected main bootstrap')
    raise RuntimeError('serverless main must not bootstrap in parser')
sys.path.insert(0, {str(source)!r})
from app.services.pdf import bounded_extract
assert 'Gravity' in bounded_extract(Path({str(data_path)!r}).read_bytes())[0]
''')
    environment = dict(os.environ, VERCEL='1', DATABASE_URL='deliberately-invalid-test-database')
    result = subprocess.run([sys.executable, str(script)], env=environment, capture_output=True, timeout=20)
    assert result.returncode == 0, result.stderr.decode(errors='replace')
    assert not marker.exists()


def test_real_hosted_upload_learning_refresh_and_isolation(visitors, monkeypatch):
    a, b = visitors
    monkeypatch.setattr(routes, 'bounded_extract', pdf.bounded_extract)
    response = a.post('/api/documents', files={'file':('notes.pdf',pdf_bytes(TEXT),'application/pdf')})
    assert response.status_code == 201, response.text
    document = response.json()
    did = document['id']
    concepts = a.get(f'/api/documents/{did}/concepts').json()
    assert all(concept['excerpt'] in document['text'] for concept in concepts)
    q = quiz(a, did)
    definitions = {concept['topic']:concept['definition'] for concept in concepts}
    answers = {question['id']:question['options'].index(definitions[question['topic']]) for question in q['questions']}
    result = a.post(f"/api/quizzes/{q['id']}/submit", json={'answers':answers}).json()
    assert result['score'] == 100
    assert all(detail['explanation'] in document['text'] for detail in result['details'])
    assert any(row['id'] == did and row['pages'] == document['pages'] for row in a.get('/api/documents').json())
    assert a.get(f"/api/quizzes/{q['id']}").json()['result'] == result
    analytics = a.get('/api/analytics').json()
    assert analytics['completed'] == 1 and analytics['recommendations']
    assert b.get(f'/api/documents/{did}/concepts').status_code == 404
    assert b.get(f"/api/quizzes/{q['id']}").status_code == 404
    assert b.get('/api/analytics').json()['completed'] == 0


def test_simultaneous_uploads_use_database_admission_and_recover(visitors, monkeypatch):
    a, b = visitors
    entered, finish = threading.Event(), threading.Event()
    def paused(data):
        entered.set()
        assert finish.wait(10)
        return pdf.bounded_extract(data)
    monkeypatch.setattr(routes, 'bounded_extract', paused)
    with ThreadPoolExecutor(max_workers=2) as pool:
        pending = pool.submit(upload, a)
        try:
            assert entered.wait(5)
            busy = upload(b)
            assert busy.status_code == 503
            assert busy.json()['detail'] == 'The demo is processing another request. Retry shortly.'
        finally:
            finish.set()
        assert pending.result(timeout=15).status_code == 201
    monkeypatch.setattr(routes, 'bounded_extract', pdf.bounded_extract)
    assert upload(b).status_code == 201
    assert len(a.get('/api/documents').json()) == len(b.get('/api/documents').json()) == 2


def test_postgresql_document_persistence_when_test_database_available():
    """Optional real PostgreSQL check; never reads production DATABASE_URL.

    A connection-local temporary table shadows documents without changing existing
    application tables. Its outer transaction is always rolled back.
    """
    url = os.environ.get('STUDYFORGE_TEST_POSTGRES_URL')
    if not url:
        pytest.skip('No dedicated PostgreSQL test connection; live Neon persistence remains unverified.')
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session
    from app.models import Document
    if url.startswith('postgres://'):
        url = 'postgresql+psycopg://' + url[len('postgres://'):]
    elif url.startswith('postgresql://'):
        url = 'postgresql+psycopg://' + url[len('postgresql://'):]
    assert url.startswith('postgresql+psycopg://'), 'A dedicated PostgreSQL test database is required.'
    database = create_engine(url, hide_parameters=True, connect_args={'connect_timeout':5})
    try:
        pages = pdf.bounded_extract(pdf_bytes(TEXT))
        with database.connect() as connection:
            transaction = connection.begin()
            try:
                connection.exec_driver_sql('CREATE TEMP TABLE documents (id SERIAL PRIMARY KEY, title VARCHAR(200) NOT NULL, text TEXT NOT NULL, pages JSONB NOT NULL, demo BOOLEAN NOT NULL) ON COMMIT DROP')
                with Session(bind=connection, join_transaction_mode='create_savepoint') as session:
                    row = Document(title='Synthetic parser regression', text='\n\n'.join(pages), pages=pages, demo=False)
                    session.add(row)
                    session.commit()
                    identity = row.id
                    session.expunge_all()
                    restored = session.scalar(select(Document).where(Document.id == identity))
                    assert restored.pages == pages and restored.text == '\n\n'.join(pages)
            finally:
                transaction.rollback()
    finally:
        database.dispose()
