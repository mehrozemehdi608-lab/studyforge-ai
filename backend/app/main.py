from contextlib import asynccontextmanager
from contextlib import suppress
import asyncio
from fastapi import FastAPI
from sqlalchemy import select
from .models import Base, engine, SessionLocal, Document
from .services.demo import DEMO_TITLE, DEMO_PAGES
from .routers.api import router
from .routers.discover import router as discover_router
from .services.discover import purge_expired
from .hosting import install_frontend, preview_guard, validate_public_database

async def clean_resource_cache():
    while True:
        await asyncio.sleep(3600)
        with SessionLocal() as db:
            purge_expired(db)
@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        validate_public_database(engine, db, Document)
        purge_expired(db)
        if not db.scalar(select(Document).where(Document.demo == True)):
            db.add(Document(title=DEMO_TITLE, text='\n\n'.join(DEMO_PAGES), pages=DEMO_PAGES, demo=True)); db.commit()
    cleanup = asyncio.create_task(clean_resource_cache())
    try:
        yield
    finally:
        cleanup.cancel()
        with suppress(asyncio.CancelledError):
            await cleanup
app = FastAPI(title='StudyForge AI', version='1.0.0', lifespan=lifespan)
app.include_router(router)
app.include_router(discover_router)
app.middleware('http')(preview_guard)
install_frontend(app)
