from sqlalchemy import create_engine, String, Text, Boolean, ForeignKey, JSON as SQLJSON
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.pool import NullPool
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from dotenv import load_dotenv
import os
load_dotenv()
class Base(DeclarativeBase): pass
JSON = SQLJSON().with_variant(JSONB(), 'postgresql')
database_url = os.getenv('DATABASE_URL', 'sqlite:///./studyforge.db')
if database_url.startswith('postgres://'):
    database_url = 'postgresql+psycopg://' + database_url[len('postgres://'):]
elif database_url.startswith('postgresql://'):
    database_url = 'postgresql+psycopg://' + database_url[len('postgresql://'):]
if os.getenv('VERCEL') and not database_url.startswith('postgresql+psycopg://'):
    raise RuntimeError('Vercel requires a dedicated shared PostgreSQL DATABASE_URL; local SQLite is never deployed.')
engine = create_engine(database_url, **(
    {'poolclass': NullPool, 'connect_args': {'connect_timeout': 5}}
    if database_url.startswith('postgresql') else {'connect_args': {'check_same_thread': False}}))
from sqlalchemy import event

@event.listens_for(engine, 'checkout')
def public_connection_limits(connection, record, proxy):
    from .auth_config import enabled
    if engine.dialect.name == 'sqlite' and (enabled() or os.getenv('PUBLIC_DEMO', 'false').strip().lower() == 'true'):
        page_size = connection.execute('PRAGMA page_size').fetchone()[0]
        connection.execute(f'PRAGMA max_page_count={32 * 1024**2 // page_size}')
        connection.execute('PRAGMA busy_timeout=1000')
SessionLocal = sessionmaker(engine)
class Document(Base):
    __tablename__ = 'documents'
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    text: Mapped[str] = mapped_column(Text)
    pages: Mapped[list] = mapped_column(JSON)
    demo: Mapped[bool] = mapped_column(Boolean, default=False)
class Quiz(Base):
    __tablename__ = 'quizzes'
    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey('documents.id'))
    questions: Mapped[list] = mapped_column(JSON)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[str] = mapped_column(String)

class StudyMaterial(Base):
    __tablename__ = 'study_material'
    # Content and provider fingerprint keep material isolated across models.
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey('documents.id'))
    concepts: Mapped[list] = mapped_column(JSON)
    questions: Mapped[list] = mapped_column(JSON)

class ResourceCache(Base):
    __tablename__ = 'resource_cache'
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    service: Mapped[str] = mapped_column(String(20))
    payload: Mapped[dict] = mapped_column(JSON)
    fetched_at: Mapped[float] = mapped_column()
    expires_at: Mapped[float] = mapped_column()
class VisitorSession(Base):
    __tablename__ = 'visitor_sessions'
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires_at: Mapped[float] = mapped_column(index=True)

class VisitorRecord(Base):
    __tablename__ = 'visitor_records'
    kind: Mapped[str] = mapped_column(String(10), primary_key=True)
    record_id: Mapped[int] = mapped_column(primary_key=True)
    owner: Mapped[str] = mapped_column(String(64), index=True)

class DemoBudget(Base):
    __tablename__ = 'demo_budget'
    id: Mapped[int] = mapped_column(primary_key=True)
    lease_until: Mapped[float] = mapped_column(default=0)
    lease_owner: Mapped[str] = mapped_column(String(64), default='')
    window: Mapped[int] = mapped_column(default=0)
    hits: Mapped[int] = mapped_column(default=0)

class AccountUser(Base):
    __tablename__ = 'account_users'
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    google_sub: Mapped[str] = mapped_column(String(255), unique=True)
    display_name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(320))
    picture_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    created_at: Mapped[str] = mapped_column(String)
    last_login: Mapped[str] = mapped_column(String)

class LoginSession(Base):
    __tablename__ = 'login_sessions'
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey('account_users.id'), index=True)
    csrf_secret: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[float] = mapped_column(index=True)

class OAuthFlow(Base):
    __tablename__ = 'oauth_flows'
    state_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    browser_hash: Mapped[str] = mapped_column(String(64))
    nonce: Mapped[str] = mapped_column(String(64))
    verifier: Mapped[str] = mapped_column(String(128))
    expires_at: Mapped[float] = mapped_column(index=True)

class AccountRecord(Base):
    __tablename__ = 'account_records'
    kind: Mapped[str] = mapped_column(String(10), primary_key=True)
    record_id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey('account_users.id'), index=True)

def get_db():
    from .services.public_demo import current_visitor, transaction_limits
    from .services.auth import current_identity
    with SessionLocal() as session:
        transaction_limits(session)
        session.info['visitor'] = current_visitor.get()
        identity = current_identity.get()
        session.info['user_id'] = identity['user']['id'] if identity else None
        yield session
