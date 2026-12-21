"""Pydantic schemas for request/response validation."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# ---- Projects ----

class ProjectBase(BaseModel):
    name: str = Field(min_length=1)
    description: str | None = None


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


class TicketCreate(TicketBase):
    pass


class TicketUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    status: str | None = Field(default=None, min_length=1)
    priority: str | None = Field(default=None, min_length=1)
    description: str | None = Field(default=None, min_length=1)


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


class CommentCreate(CommentBase):
    pass


class CommentResponse(CommentBase):
    id: UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)