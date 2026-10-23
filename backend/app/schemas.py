from pydantic import BaseModel, Field, ConfigDict, StrictInt
class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    text: str
    pages: list[str]
    demo: bool
class Concept(BaseModel):
    id: str
    topic: str
    definition: str | None
    excerpt: str
    page: int
    ambiguous: bool = False
class QuizRequest(BaseModel):
    document_id: int
    topics: list[str] = Field(default_factory=list, max_length=100)
    count: int = Field(default=5, ge=1, le=20)
class QuestionOut(BaseModel):
    kind: str = "definition-template"
    page: int | None = None
    id: str
    topic: str
    prompt: str
    options: list[str]
class QuizOut(BaseModel):
    id: int
    document_id: int
    questions: list[QuestionOut]
class AnswerRequest(BaseModel):
    answers: dict[str, StrictInt] = Field(max_length=20)
class DetailOut(BaseModel):
    topic: str
    correct: bool
    selected: str
    expected: str
    explanation: str
    page: int
class ResultOut(BaseModel):
    completed_at: str | None = None
    score: int
    details: list[DetailOut]
class TopicOut(BaseModel):
    topic: str
    correct: int
    total: int
    accuracy: float
    document_id: int
    document_title: str = ""
    recent_accuracy: float
    recent_total: int
class HistoryOut(BaseModel):
    id: int
    score: int
    date: str
    document_id: int
    schema_version: int = 1
class RecommendationOut(BaseModel):
    document_id: int | None = None
    document_title: str = ""
    topic: str
    reason: str
class AnalyticsOut(BaseModel):
    documents: int
    completed: int
    average: int
    weak: int
    topics: list[TopicOut]
    history: list[HistoryOut]
    recommendations: list[RecommendationOut]
class SettingsOut(BaseModel):
    public_demo: bool = False
    provider: str
    status: str
    description: str
    future_provider: str

class ResetRequest(BaseModel):
    confirm: bool = False

class ResetOut(BaseModel):
    reset_quizzes: int

class QuizReviewOut(QuizOut):
    result: ResultOut | None
