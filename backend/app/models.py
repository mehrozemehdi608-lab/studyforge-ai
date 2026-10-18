from sqlalchemy import create_engine, String, Text, Boolean, ForeignKey, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from dotenv import load_dotenv
import os
load_dotenv()
class Base(DeclarativeBase): pass
engine = create_engine(os.getenv('DATABASE_URL', 'sqlite:///./studyforge.db'), connect_args={'check_same_thread': False})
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
def get_db():
    with SessionLocal() as session: yield session
