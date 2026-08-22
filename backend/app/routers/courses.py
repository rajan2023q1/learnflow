"""/courses endpoints — course creation, editing, publishing state machine,
listing, viewing, and deletion (UC-2)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db, utcnow
from ..deps import UserContext, get_optional_current_user, require_instructor
from ..models import Course
from ..schemas import CourseCreate, CourseResponse, CourseUpdate, ErrorResponse

router = APIRouter(prefix="/courses", tags=["courses"])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=CourseResponse,
    summary="Create a new draft course",
    description=(
        "Create a new course in draft status (US-001, AC-001-01). Requires an "
        "instructor role. The title must be non-empty."
    ),
    responses={
        status.HTTP_201_CREATED: {
            "description": "Course created successfully in draft status.",
        },
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Authentication credentials were missing or invalid.",
        },
        status.HTTP_403_FORBIDDEN: {
            "model": ErrorResponse,
            "description": "Caller does not have instructor permissions.",
        },
        422: {
            "description": "Validation failed — missing or empty title.",
        },
    },
)
async def create_course(
    payload: CourseCreate,
    user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> Course:
    """Create a new course in draft status (US-001, AC-001-01).

    Persists the course with initial status 'draft' owned by the authenticated
    instructor."""
    course = Course(
        title=payload.title,
        description=payload.description,
        status="draft",
        instructor_id=user.id,
    )
    db.add(course)
    await db.commit()
    await db.refresh(course)
    return course


@router.get(
    "",
    response_model=list[CourseResponse],
    summary="List published courses in public catalog",
    description=(
        "Public course catalog — list all published courses ordered by creation date "
        "descending (US-006, AC-006-01). Accessible without authentication."
    ),
    responses={
        status.HTTP_200_OK: {
            "description": "List of published courses.",
        },
    },
)
async def list_published_courses(
    db: AsyncSession = Depends(get_db),
) -> list[Course]:
    """Public course catalog — list published courses (US-006, AC-006-01).

    Returns all courses with status 'published' ordered by creation date descending."""
    result = await db.execute(
        select(Course).where(Course.status == "published").order_by(Course.created_at.desc())
    )
    return list(result.scalars().all())


@router.get(
    "/my-courses",
    response_model=list[CourseResponse],
    summary="List courses created by the authenticated instructor",
    description=(
        "Instructor portfolio — list all courses created by the caller ordered "
        "by creation date descending (US-005, AC-005-01)."
    ),
    responses={
        status.HTTP_200_OK: {
            "description": "List of courses owned by the authenticated instructor.",
        },
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Authentication credentials were missing or invalid.",
        },
        status.HTTP_403_FORBIDDEN: {
            "model": ErrorResponse,
            "description": "Caller does not have instructor permissions.",
        },
    },
)
async def list_my_courses(
    user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> list[Course]:
    """Instructor portfolio — list all courses created by the caller (US-005, AC-005-01).

    Returns all courses owned by the calling instructor regardless of publication status."""
    result = await db.execute(
        select(Course).where(Course.instructor_id == user.id).order_by(Course.created_at.desc())
    )
    return list(result.scalars().all())


@router.get(
    "/{id}",
    response_model=CourseResponse,
    summary="Get a single course by ID",
    description=(
        "Get single course by ID (AC-006-02, AC-006-03). Published courses are accessible "
        "to anyone. Draft courses are restricted to their owning instructor."
    ),
    responses={
        status.HTTP_200_OK: {
            "description": "Course details retrieved successfully.",
        },
        status.HTTP_403_FORBIDDEN: {
            "model": ErrorResponse,
            "description": "Caller does not have permission to view this draft course.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Course with the given ID was not found.",
        },
    },
)
async def get_course(
    id: uuid.UUID,
    user: UserContext | None = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
) -> Course:
    """Get single course by ID (AC-006-02, AC-006-03).

    Published courses are accessible to anyone. Draft courses are restricted to
    their owning instructor.
    """
    course = (await db.execute(select(Course).where(Course.id == id))).scalar_one_or_none()
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )
    if course.status == "draft":
        if user is None or course.instructor_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to view this draft course",
            )
    return course


@router.patch(
    "/{id}",
    response_model=CourseResponse,
    summary="Update title or description of an owned course",
    description=(
        "Edit title and/or description of an owned course (US-002, AC-002-01, AC-002-02). "
        "Only the owning instructor can modify the course."
    ),
    responses={
        status.HTTP_200_OK: {
            "description": "Course updated successfully.",
        },
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Authentication credentials were missing or invalid.",
        },
        status.HTTP_403_FORBIDDEN: {
            "model": ErrorResponse,
            "description": "Caller is not the owning instructor of this course.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Course with the given ID was not found.",
        },
        422: {
            "description": "Validation failed — title is empty.",
        },
    },
)
async def update_course(
    id: uuid.UUID,
    payload: CourseUpdate,
    user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> Course:
    """Edit title and/or description of an owned course (US-002, AC-002-01, AC-002-02).

    Updates title and/or description attributes if provided and touches updated_at."""
    course = (await db.execute(select(Course).where(Course.id == id))).scalar_one_or_none()
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )
    if course.instructor_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this course",
        )

    if payload.title is not None:
        course.title = payload.title
    if payload.description is not None:
        course.description = payload.description

    course.updated_at = utcnow()
    await db.commit()
    await db.refresh(course)
    return course


@router.post(
    "/{id}/publish",
    response_model=CourseResponse,
    summary="Publish a draft course",
    description=(
        "Publish a draft course (US-003, AC-003-01, AC-003-02). Requires non-empty "
        "title and description. Only the owning instructor can publish the course."
    ),
    responses={
        status.HTTP_200_OK: {
            "description": "Course published successfully.",
        },
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Authentication credentials were missing or invalid.",
        },
        status.HTTP_403_FORBIDDEN: {
            "model": ErrorResponse,
            "description": "Caller is not the owning instructor of this course.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Course with the given ID was not found.",
        },
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ErrorResponse,
            "description": "Cannot publish course without a non-empty title and description.",
        },
    },
)
async def publish_course(
    id: uuid.UUID,
    user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> Course:
    """Publish a draft course (US-003, AC-003-01, AC-003-02).

    Transitions status from 'draft' to 'published' after verifying title and description exist."""
    course = (await db.execute(select(Course).where(Course.id == id))).scalar_one_or_none()
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )
    if course.instructor_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this course",
        )

    if not course.title or not course.title.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cannot publish course without a title",
        )
    if not course.description or not course.description.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cannot publish course without a description",
        )

    course.status = "published"
    course.updated_at = utcnow()
    await db.commit()
    await db.refresh(course)
    return course


@router.post(
    "/{id}/unpublish",
    response_model=CourseResponse,
    summary="Unpublish a published course",
    description=(
        "Revert a published course back to draft (US-004, AC-004-01, AC-004-02). "
        "Only the owning instructor can unpublish the course."
    ),
    responses={
        status.HTTP_200_OK: {
            "description": "Course unpublished successfully.",
        },
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Authentication credentials were missing or invalid.",
        },
        status.HTTP_403_FORBIDDEN: {
            "model": ErrorResponse,
            "description": "Caller is not the owning instructor of this course.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Course with the given ID was not found.",
        },
    },
)
async def unpublish_course(
    id: uuid.UUID,
    user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> Course:
    """Revert a published course back to draft (US-004, AC-004-01, AC-004-02).

    Transitions status from 'published' to 'draft'."""
    course = (await db.execute(select(Course).where(Course.id == id))).scalar_one_or_none()
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )
    if course.instructor_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this course",
        )

    course.status = "draft"
    course.updated_at = utcnow()
    await db.commit()
    await db.refresh(course)
    return course


@router.delete(
    "/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    summary="Delete an owned course",
    description=(
        "Delete an owned course (US-007, AC-007-01, AC-007-02). "
        "Only the owning instructor can delete the course."
    ),
    responses={
        status.HTTP_204_NO_CONTENT: {
            "description": "Course deleted successfully.",
        },
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Authentication credentials were missing or invalid.",
        },
        status.HTTP_403_FORBIDDEN: {
            "model": ErrorResponse,
            "description": "Caller is not the owning instructor of this course.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Course with the given ID was not found.",
        },
    },
)
async def delete_course(
    id: uuid.UUID,
    user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete an owned course (US-007, AC-007-01, AC-007-02).

    Permanently deletes the course record from the database."""
    course = (await db.execute(select(Course).where(Course.id == id))).scalar_one_or_none()
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )
    if course.instructor_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this course",
        )

    await db.delete(course)
    await db.commit()
    return None

