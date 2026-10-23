"""Version 2 contracts. Private keys are never part of public question schemas."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints, TypeAdapter, model_validator, field_validator

Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class StrictModel(BaseModel):
    model_config = ConfigDict(strict=True, extra='forbid')


class Option(StrictModel):
    id: Identifier
    text: Text


class QuestionBase(StrictModel):
    schema_version: Literal[2]
    engine_version: Identifier
    id: Identifier
    kind: Identifier  # Generator provenance, independent of interaction type.
    topic: Text
    prompt: Text
    page: int = Field(ge=1)
    difficulty: Literal['easy', 'medium', 'hard', 'unrated']

    @field_validator('schema_version', mode='before')
    @classmethod
    def strict_version(cls, value):
        if type(value) is not int or value != 2:
            raise ValueError('Unsupported schema version')
        return value


class SelectQuestion(QuestionBase):
    options: list[Option] = Field(min_length=2, max_length=10)

    @model_validator(mode='after')
    def distinct_options(self):
        if len({o.id for o in self.options}) != len(self.options):
            raise ValueError('Duplicate option IDs')
        if len({' '.join(o.text.split()).casefold() for o in self.options}) != len(self.options):
            raise ValueError('Duplicate option text')
        return self


class SingleQuestion(SelectQuestion):
    question_type: Literal['single_select']


class BooleanQuestion(QuestionBase):
    question_type: Literal['true_false']


class MultipleQuestion(SelectQuestion):
    question_type: Literal['multi_select']


class PrivateSingle(SingleQuestion):
    correct_option_id: Identifier
    explanation: Text
    fact_id: Identifier
    rule_id: Identifier

    @model_validator(mode='after')
    def valid_key(self):
        if self.correct_option_id not in {o.id for o in self.options}:
            raise ValueError('Unknown correct option')
        return self


class PrivateBoolean(BooleanQuestion):
    correct_answer: StrictBool
    explanation: Text
    fact_id: Identifier
    rule_id: Identifier


class PrivateMultiple(MultipleQuestion):
    correct_option_ids: list[Identifier] = Field(min_length=2, max_length=9)
    explanation: Text
    fact_id: Identifier
    rule_id: Identifier

    @model_validator(mode='after')
    def valid_keys(self):
        keys = set(self.correct_option_ids)
        if (len(keys) != len(self.correct_option_ids) or not keys < {o.id for o in self.options}):
            raise ValueError('Expected distinct correct options and at least one distractor')
        return self


PublicQuestion = Annotated[SingleQuestion | BooleanQuestion | MultipleQuestion, Field(discriminator='question_type')]
PrivateQuestion = Annotated[PrivateSingle | PrivateBoolean | PrivateMultiple, Field(discriminator='question_type')]
private_questions = TypeAdapter(list[PrivateQuestion])


class SingleAnswer(StrictModel):
    question_type: Literal['single_select']
    option_id: Identifier


class BooleanAnswer(StrictModel):
    question_type: Literal['true_false']
    value: StrictBool


class MultipleAnswer(StrictModel):
    question_type: Literal['multi_select']
    option_ids: list[Identifier] = Field(min_length=1, max_length=10)

    @model_validator(mode='after')
    def distinct(self):
        if len(set(self.option_ids)) != len(self.option_ids):
            raise ValueError('Duplicate selections')
        return self


Answer = Annotated[SingleAnswer | BooleanAnswer | MultipleAnswer, Field(discriminator='question_type')]


class AdvancedAnswers(StrictModel):
    schema_version: Literal[2]
    answers: dict[Identifier, Answer] = Field(min_length=1, max_length=20)

    @field_validator('schema_version', mode='before')
    @classmethod
    def strict_version(cls, value):
        return QuestionBase.strict_version(value)


class AdvancedRequest(StrictModel):
    document_id: int = Field(ge=1)
    topics: list[Identifier] = Field(default_factory=list, max_length=100)
    count: int = Field(default=5, ge=1, le=20)
    difficulty: Literal['easy', 'medium', 'hard'] = 'easy'
    question_types: list[Literal['single_select', 'true_false', 'multi_select']] = Field(
        default_factory=lambda: ['single_select'], min_length=1, max_length=3)

    @model_validator(mode='after')
    def distinct_types(self):
        if len(set(self.question_types)) != len(self.question_types):
            raise ValueError('Duplicate question types')
        return self


class AdvancedQuizOut(StrictModel):
    schema_version: Literal[2] = 2
    id: int
    document_id: int
    questions: list[PublicQuestion]
    result: 'AdvancedResult | None' = None
    notice: str = ''


class AdvancedDetail(StrictModel):
    question_id: Identifier
    question_type: Literal['single_select', 'true_false', 'multi_select']
    topic: str
    correct: bool
    selected: str
    expected: str
    explanation: str
    page: int
    answer: Answer
    expected_answer: Answer
    difficulty: Literal['easy', 'medium', 'hard', 'unrated']


class AdvancedResult(StrictModel):
    schema_version: Literal[2] = 2
    score: int
    completed_at: str
    details: list[AdvancedDetail]
