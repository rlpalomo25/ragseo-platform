from datetime import date

from pydantic import BaseModel, Field

CALENDAR_STATUSES = {
    "planned",
    "in_progress",
    "awaiting_approval",
    "approved",
    "published",
    "cancelled",
}
CALENDAR_PRIORITIES = {"low", "normal", "high"}


class CalendarEntryCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    brief: str | None = None
    brand: str | None = Field(default=None, max_length=50)
    content_type: str | None = Field(default=None, max_length=100)
    target_keyword: str | None = Field(default=None, max_length=500)
    planned_date: date | None = None
    due_date: date | None = None
    priority: str = Field(default="normal")
    owner_user_id: str | None = None
    notes: str | None = None


class CalendarEntryUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=500)
    brief: str | None = None
    brand: str | None = Field(default=None, max_length=50)
    content_type: str | None = Field(default=None, max_length=100)
    target_keyword: str | None = Field(default=None, max_length=500)
    planned_date: date | None = None
    due_date: date | None = None
    status: str | None = None
    priority: str | None = None
    owner_user_id: str | None = None
    notes: str | None = None


class CalendarEntryResponse(BaseModel):
    id: str
    title: str
    brief: str | None = None
    brand: str | None = None
    content_type: str | None = None
    target_keyword: str | None = None
    planned_date: str | None = None
    due_date: str | None = None
    status: str
    priority: str
    owner_user_id: str | None = None
    owner_username: str | None = None
    created_by: str | None = None
    job_id: str | None = None
    job_status: str | None = None
    publication_id: str | None = None
    publication_url: str | None = None
    notes: str | None = None
    created_at: str
    updated_at: str


class CalendarListResponse(BaseModel):
    entries: list[CalendarEntryResponse] = Field(default_factory=list)


class CalendarCreateJobResponse(BaseModel):
    entry: CalendarEntryResponse
    job_id: str
