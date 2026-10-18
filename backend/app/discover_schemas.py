from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class DiscoverTopic(BaseModel):
    topic: str
    reason: str
    weak: bool
    recent_accuracy: float | None = None


class DiscoverTopics(BaseModel):
    document_id: int
    topics: list[DiscoverTopic]
    notice: str = ''


class DiscoverRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    document_id: int = Field(gt=0)
    topic: str = Field(min_length=2, max_length=200)
    demo: bool = False


class VideoResource(BaseModel):
    id: str
    title: str
    channel: str
    thumbnail: str | None
    view_count: int | None
    url: str


class ResearchResource(BaseModel):
    title: str
    authors: list[str]
    year: int
    doi: str
    url: str
    abstract: str | None
    resource_type: str
    source: str


class ResourceSection(BaseModel):
    status: Literal['live', 'cached', 'setup', 'disabled', 'unavailable']
    notice: str
    search_url: str
    fetched_at: str | None


class VideoSection(ResourceSection):
    items: list[VideoResource]


class ResearchSection(ResourceSection):
    items: list[ResearchResource]


class DiscoverResponse(BaseModel):
    document_id: int
    topic: str
    reason: str
    youtube: VideoSection
    research: ResearchSection
