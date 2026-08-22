"""/courses endpoints — course creation, metadata updates, state machine
(draft <-> published), portfolio & catalog listings, and deletion.
Follows UC-2 requirements and design docs."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db, utcnow
from ..deps import UserContext, get_optional_user, require_instructor
from ..models import Course
from ..schemas import CourseResponse, CreateCourseRequest, ErrorResponse, UpdateCourseRequest

router = APIRouter(tags=["courses"])


@router.post(
    "/courses",
    response_model=CourseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new course",
    description=(
        "Create a new course in draft status. Requires instructor authorization. "
        "The course is assigned to the authenticated instructor."
    ),
    responses={
        status.HTTP_201_CREATED: {
            "description": "Course successfully created in draft state.",
        },
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Authentication token missing or invalid.",
        },
        status.HTTP_403_FORBIDDEN: {
            "model": ErrorResponse,
            "description": "User is not authorized as an instructor.",
        },
    },
)
async def create_course(
    payload: CreateCourseRequest,
    user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> Course:
    """Create a new course in draft status (UC-2).

    Only users with the instructor role can create courses. The new course's
    instructor_id is set to the current user's ID."""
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
    "/courses",
    response_model=list[CourseResponse],
    summary="List published courses",
    description=(
        "Retrieve a list of all published courses available in the public catalog. "
        "Draft courses are excluded from this listing."
    ),
    responses={
        status.HTTP_200_OK: {
            "description": "List of all published courses.",
        },
    },
)
async def list_published_courses(
    db: AsyncSession = Depends(get_db),
) -> list[Course]:
    """Retrieve all published courses for the public catalog (UC-2).

    Unauthenticated and authenticated users can view published courses."""
    result = await db.execute(select(Course).where(Course.status == "published"))
    return list(result.scalars().all())


@router.get(
    "/instructor/courses",
    response_model=list[CourseResponse],
    summary="List instructor's courses",
    description=(
        "Retrieve all courses (drafts and published) owned by the authenticated instructor."
    ),
    responses={
        status.HTTP_200_OK: {
            "description": "List of courses created by the instructor.",
        },
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Authentication token missing or invalid.",
        },
        status.HTTP_403_FORBIDDEN: {
            "model": ErrorResponse,
            "description": "User is not authorized as an instructor.",
        },
    },
)
@router.get(
    "/courses/mine",
    response_model=list[CourseResponse],
    summary="List instructor's courses (alias)",
    description=(
        "Alias for /instructor/courses. Retrieve all courses owned by the authenticated instructor."
    ),
    responses={
        status.HTTP_200_OK: {
            "description": "List of courses created by the instructor.",
        },
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Authentication token missing or invalid.",
        },
        status.HTTP_403_FORBIDDEN: {
            "model": ErrorResponse,
            "description": "User is not authorized as an instructor.",
        },
    },
)
async def list_instructor_courses(
    user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> list[Course]:
    """Retrieve all courses owned by the authenticated instructor (UC-2).

    Includes both draft and published courses in the instructor's portfolio."""
    result = await db.execute(select(Course).where(Course.instructor_id == user.id))
    return list(result.scalars().all())


@router.get(
    "/courses/{course_id}",
    response_model=CourseResponse,
    summary="Get course details by ID",
    description=(
        "Fetch a single course by its unique ID. Published courses are accessible "
        "to anyone. Draft courses are only accessible to the course's instructor."
    ),
    responses={
        status.HTTP_200_OK: {
            "description": "Course details.",
        },
        status.HTTP_403_FORBIDDEN: {
            "model": ErrorResponse,
            "description": "Attempted to view a draft course without owning it.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Course with the specified ID was not found.",
        },
    },
)
async def get_course(
    course_id: uuid.UUID,
    user: UserContext | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> Course:
    """Fetch details of a single course by ID (UC-2).

    Published courses can be viewed by anyone (including unauthenticated guests).
    Draft courses can only be viewed by the instructor who owns them."""
    result = await db.execute(select(Course).where(Course.id == course_id))
    course = result.scalar_one_or_none()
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


@router.put(
    "/courses/{course_id}",
    response_model=CourseResponse,
    summary="Update course details (PUT)",
    description=(
        "Update the title and description of a course owned by the instructor."
    ),
    responses={
        status.HTTP_200_OK: {
            "description": "Course updated successfully.",
        },
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Authentication token missing or invalid.",
        },
        status.HTTP_403_FORBIDDEN: {
            "model": ErrorResponse,
            "description": "User does not own this course or is not an instructor.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Course not found.",
        },
    },
)
@router.patch(
    "/courses/{course_id}",
    response_model=CourseResponse,
    summary="Update course details (PATCH)",
    description=(
        "Update the title and description of a course owned by the instructor."
    ),
    responses={
        status.HTTP_200_OK: {
            "description": "Course updated successfully.",
        },
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Authentication token missing or invalid.",
        },
        status.HTTP_403_FORBIDDEN: {
            "model": ErrorResponse,
            "description": "User does not own this course or is not an instructor.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Course not found.",
        },
    },
)
async def update_course(
    course_id: uuid.UUID,
    payload: UpdateCourseRequest,
    user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> Course:
    """Update title and description of an existing course (UC-2).

    Only the course's instructor can perform updates."""
    result = await db.execute(select(Course).where(Course.id == course_id))
    course = result.scalar_one_or_none()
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

    course.title = payload.title
    course.description = payload.description
    course.updated_at = utcnow()
    await db.commit()
    await db.refresh(course)
    return course


@router.post(
    "/courses/{course_id}/publish",
    response_model=CourseResponse,
    summary="Publish a course",
    description=(
        "Transition a draft course to published status. Requires non-empty "
        "title and description. Only the course's instructor can publish it."
    ),
    responses={
        status.HTTP_200_OK: {
            "description": "Course successfully published.",
        },
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Authentication token missing or invalid.",
        },
        status.HTTP_403_FORBIDDEN: {
            "model": ErrorResponse,
            "description": "User does not own this course or is not an instructor.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Course not found.",
        },
        status.HTTP_422_UNPROCESSABLE_ENTITY: {
            "model": ErrorResponse,
            "description": "Course title or description is missing or blank.",
        },
    },
)
async def publish_course(
    course_id: uuid.UUID,
    user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> Course:
    """Publish a draft course to make it publicly visible (UC-2).

    Validates that title and description are non-empty before updating status to 'published'."""
    result = await db.execute(select(Course).where(Course.id == course_id))
    course = result.scalar_one_or_none()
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
    "/courses/{course_id}/unpublish",
    response_model=CourseResponse,
    summary="Unpublish a course to draft status",
    description=(
        "Transition a published course back to draft status. Only the "
        "course's instructor can unpublish it."
    ),
    responses={
        status.HTTP_200_OK: {
            "description": "Course status reverted to draft.",
        },
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Authentication token missing or invalid.",
        },
        status.HTTP_403_FORBIDDEN: {
            "model": ErrorResponse,
            "description": "User does not own this course or is not an instructor.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Course not found.",
        },
    },
)
@router.post(
    "/courses/{course_id}/draft",
    response_model=CourseResponse,
    summary="Unpublish a course to draft status (alias)",
    description=(
        "Alias for /courses/{course_id}/unpublish. Transition a published "
        "course back to draft status."
    ),
    responses={
        status.HTTP_200_OK: {
            "description": "Course status reverted to draft.",
        },
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Authentication token missing or invalid.",
        },
        status.HTTP_403_FORBIDDEN: {
            "model": ErrorResponse,
            "description": "User does not own this course or is not an instructor.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Course not found.",
        },
    },
)
async def unpublish_course(
    course_id: uuid.UUID,
    user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> Course:
    """Revert a published course back to draft status (UC-2).

    Hides the course from the public catalog while preserving course contents."""
    result = await db.execute(select(Course).where(Course.id == course_id))
    course = result.scalar_one_or_none()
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
    "/courses/{course_id}",
    response_model=None,
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a course",
    description=(
        "Permanently remove a course from the database. Only the course's "
        "instructor can delete it."
    ),
    responses={
        status.HTTP_204_NO_CONTENT: {
            "description": "Course successfully deleted.",
        },
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponse,
            "description": "Authentication token missing or invalid.",
        },
        status.HTTP_403_FORBIDDEN: {
            "model": ErrorResponse,
            "description": "User does not own this course or is not an instructor.",
        },
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "Course not found.",
        },
    },
)
async def delete_course(
    course_id: uuid.UUID,
    user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete a course permanently by ID (UC-2).

    Only the instructor who owns the course can delete it."""
    result = await db.execute(select(Course).where(Course.id == course_id))
    course = result.scalar_one_or_none()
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
    return Response(status_code=status.HTTP_204_NO_CONTENT)

