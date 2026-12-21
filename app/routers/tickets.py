"""Tickets router: create, partial update, and delete tickets."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from psycopg.errors import CheckViolation, ForeignKeyViolation, UniqueViolation

from app.db import get_connection
from app.schema import TicketCreate, TicketResponse, TicketUpdate

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.post(
    "/",
    response_model=TicketResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a ticket",
)
def create_ticket(ticket: TicketCreate) -> TicketResponse:
    """Create a new ticket under the given project."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            try:
                cur.execute(
                    """
                    INSERT INTO tickets (project_id, title, status, priority, description)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING id, project_id, title, status, priority, description, created_at, updated_at
                    """,
                    (
                        str(ticket.project_id),
                        ticket.title,
                        ticket.status,
                        ticket.priority,
                        ticket.description,
                    ),
                )
                row = cur.fetchone()
            except ForeignKeyViolation:
                conn.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="project_id references a non-existent project",
                )
            except CheckViolation:
                conn.rollback()
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="status or priority violates CHECK constraint",
                )
            except UniqueViolation:
                conn.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="duplicate entry violates uniqueness constraint",
                )
        conn.commit()

    if row is None:
        raise HTTPException(status_code=500, detail="Failed to create ticket")

    return TicketResponse(
        id=row[0],
        project_id=row[1],
        title=row[2],
        status=row[3],
        priority=row[4],
        description=row[5],
        created_at=row[6],
        updated_at=row[7],
    )


@router.patch(
    "/{ticket_id}",
    response_model=TicketResponse,
    summary="Partially update a ticket",
)
def update_ticket(ticket_id: UUID, patch: TicketUpdate) -> TicketResponse:
    """Partially update fields of an existing ticket."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            # Check existence
            cur.execute(
                "SELECT id FROM tickets WHERE id = %s",
                (str(ticket_id),),
            )
            if cur.fetchone() is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Ticket {ticket_id} not found",
                )

            # Build dynamic UPDATE
            updates = []
            params = []
            if patch.title is not None:
                updates.append("title = %s")
                params.append(patch.title)
            if patch.status is not None:
                updates.append("status = %s")
                params.append(patch.status)
            if patch.priority is not None:
                updates.append("priority = %s")
                params.append(patch.priority)
            if patch.description is not None:
                updates.append("description = %s")
                params.append(patch.description)

            if not updates:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="No fields to update",
                )

            updates.append("updated_at = NOW()")
            params.append(str(ticket_id))

            try:
                cur.execute(
                    f"""
                    UPDATE tickets
                    SET {', '.join(updates)}
                    WHERE id = %s
                    RETURNING id, project_id, title, status, priority, description, created_at, updated_at
                    """,
                    tuple(params),
                )
                row = cur.fetchone()
            except CheckViolation:
                conn.rollback()
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="status or priority violates CHECK constraint",
                )
            except UniqueViolation:
                conn.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="duplicate entry violates uniqueness constraint",
                )
        conn.commit()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket {ticket_id} not found",
        )

    return TicketResponse(
        id=row[0],
        project_id=row[1],
        title=row[2],
        status=row[3],
        priority=row[4],
        description=row[5],
        created_at=row[6],
        updated_at=row[7],
    )


@router.get(
    "/{ticket_id}",
    response_model=TicketResponse,
    summary="Get a ticket by ID",
)
def get_ticket(ticket_id: UUID) -> TicketResponse:
    """Return a single ticket by its UUID."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, project_id, title, status, priority, description, created_at, updated_at
                FROM tickets
                WHERE id = %s
                """,
                (str(ticket_id),),
            )
            row = cur.fetchone()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket {ticket_id} not found",
        )

    return TicketResponse(
        id=row[0],
        project_id=row[1],
        title=row[2],
        status=row[3],
        priority=row[4],
        description=row[5],
        created_at=row[6],
        updated_at=row[7],
    )


@router.delete(
    "/{ticket_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a ticket",
)
def delete_ticket(ticket_id: UUID) -> None:
    """Delete a ticket by its UUID (cascades to comments)."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM tickets WHERE id = %s",
                (str(ticket_id),),
            )
            if cur.rowcount == 0:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Ticket {ticket_id} not found",
                )
        conn.commit()