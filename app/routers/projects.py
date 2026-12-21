"""Projects router: create and lookup projects (needed to seed test data)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from psycopg.errors import CheckViolation, UniqueViolation

from app.db import get_connection
from app.schema import ProjectCreate, ProjectResponse

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post(
    "/",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a project",
)
def create_project(project: ProjectCreate) -> ProjectResponse:
    """Create a new project and return it."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            try:
                cur.execute(
                    """
                    INSERT INTO projects (name, description)
                    VALUES (%s, %s)
                    RETURNING id, name, description, created_at, updated_at
                    """,
                    (project.name, project.description),
                )
                row = cur.fetchone()
            except UniqueViolation:
                conn.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="project with this name already exists",
                )
            except CheckViolation:
                conn.rollback()
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="project name violates CHECK constraint",
                )
        conn.commit()

    if row is None:
        raise HTTPException(status_code=500, detail="Failed to create project")

    return ProjectResponse(
        id=row[0],
        name=row[1],
        description=row[2],
        created_at=row[3],
        updated_at=row[4],
    )


@router.get(
    "/{project_id}",
    response_model=ProjectResponse,
    summary="Get a project by ID",
)
def get_project(project_id: UUID) -> ProjectResponse:
    """Return a single project by its UUID."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, name, description, created_at, updated_at
                FROM projects
                WHERE id = %s
                """,
                (str(project_id),),
            )
            row = cur.fetchone()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project {project_id} not found",
        )

    return ProjectResponse(
        id=row[0],
        name=row[1],
        description=row[2],
        created_at=row[3],
        updated_at=row[4],
    )