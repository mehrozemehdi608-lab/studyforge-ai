from contextlib import asynccontextmanager
from contextlib import suppress
import asyncio
import os
from fastapi import FastAPI
from sqlalchemy import select
from .models import Base, engine, SessionLocal, Document, DemoBudget
from sqlalchemy.orm import Session
from .services.demo import DEMO_TITLE, DEMO_PAGES
from .routers.api import router
from .routers.discover import router as discover_router
from .routers.auth import router as auth_router
from .routers.quiz_v2 import router as quiz_v2_router
from .services.auth import AuthenticationMiddleware
from .migrations import migrate_accounts
from .services.discover import purge_expired
from .hosting import install_frontend, preview_guard, validate_public_database
from .services.public_demo import PublicDemoMiddleware, cleanup, configure_storage, _lock

async def clean_resource_cache():
    while True:
        await asyncio.sleep(60)
        with SessionLocal() as db:
            with _lock:
                cleanup(db)
                purge_expired(db)
@asynccontextmanager
async def lifespan(app):
    # The transaction advisory lock serializes cold-start schema/seed setup
    # across PostgreSQL instances, including transaction-pooled connections.
    with engine.begin() as connection:
        if engine.dialect.name == 'postgresql':
            connection.exec_driver_sql("SET LOCAL lock_timeout = '1500ms'")
            connection.exec_driver_sql("SET LOCAL statement_timeout = '5s'")
            connection.exec_driver_sql('SELECT pg_advisory_xact_lock(739400)')
        migrate_accounts(connection)
        Base.metadata.create_all(connection)
        db = Session(bind=connection)
        validate_public_database(engine, db, Document)
        configure_storage(db)
        cleanup(db)
        purge_expired(db)
        if not db.scalar(select(Document).where(Document.demo == True)):
            db.add(Document(title=DEMO_TITLE, text='\n\n'.join(DEMO_PAGES), pages=DEMO_PAGES, demo=True)); db.commit()
        if not db.get(DemoBudget, 1): db.add(DemoBudget(id=1)); db.commit()
        db.close()
    cleanup_task = None if os.getenv('VERCEL') else asyncio.create_task(clean_resource_cache())
    try:
        yield
    finally:
        if cleanup_task:
            cleanup_task.cancel()
            with suppress(asyncio.CancelledError):
                await cleanup_task
app = FastAPI(title='StudyForge AI', version='1.0.0', lifespan=lifespan)
app.include_router(router)
app.include_router(discover_router)
app.include_router(auth_router)
app.include_router(quiz_v2_router)
app.middleware('http')(preview_guard)
app.add_middleware(PublicDemoMiddleware)
app.add_middleware(AuthenticationMiddleware)
install_frontend(app)
