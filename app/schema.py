"""Pydantic schemas for request/response validation."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


# ---- Projects ----

class ProjectBase(BaseModel):
    name: str = Field(min_length=1)
    description: str | None = None

    @field_validator("name")
    @classmethod
    def _name_non_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name must not be empty or whitespace-only")
        return v.strip()


class ProjectCreate(ProjectBase):
    pass


class ProjectResponse(ProjectBase):
    id: UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ---- Tickets ----

class TicketBase(BaseModel):
    project_id: UUID
    title: str = Field(min_length=1)
    status: str = "open"
    priority: str = "medium"
    description: str | None = None

    @field_validator("title")
    @classmethod
    def _title_non_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("title must not be empty or whitespace-only")
        return v.strip()


class TicketCreate(TicketBase):
    pass


class TicketUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    status: str | None = Field(default=None, min_length=1)
    priority: str | None = Field(default=None, min_length=1)
    description: str | None = Field(default=None, min_length=1)

    @field_validator("title", "description")
    @classmethod
    def _update_text_non_blank(cls, v: str | None) -> str | None:
        if v is None:
            return None
        if not v.strip():
            raise ValueError("must not be empty or whitespace-only")
        return v.strip()


class TicketResponse(TicketBase):
    id: UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ---- Comments ----

class CommentBase(BaseModel):
    ticket_id: UUID
    author: str = Field(min_length=1)
    content: str = Field(min_length=1)

    @field_validator("author", "content")
    @classmethod
    def _text_non_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("must not be empty or whitespace-only")
        return v.strip()


class CommentCreate(CommentBase):
    pass


class CommentResponse(CommentBase):
    id: UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)