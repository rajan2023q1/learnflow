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
from ..schemas import CreateCourseRequest, CourseResponse, UpdateCourseRequest

router = APIRouter(tags=["courses"])


@router.post("/courses", response_model=CourseResponse, status_code=status.HTTP_201_CREATED)
async def create_course(
    payload: CreateCourseRequest,
    user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
):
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


@router.get("/courses", response_model=list[CourseResponse])
async def list_published_courses(
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Course).where(Course.status == "published"))
    return list(result.scalars().all())


@router.get("/instructor/courses", response_model=list[CourseResponse])
@router.get("/courses/mine", response_model=list[CourseResponse])
async def list_instructor_courses(
    user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Course).where(Course.instructor_id == user.id))
    return list(result.scalars().all())


@router.get("/courses/{course_id}", response_model=CourseResponse)
async def get_course(
    course_id: uuid.UUID,
    user: UserContext | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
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


@router.put("/courses/{course_id}", response_model=CourseResponse)
@router.patch("/courses/{course_id}", response_model=CourseResponse)
async def update_course(
    course_id: uuid.UUID,
    payload: UpdateCourseRequest,
    user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
):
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


@router.post("/courses/{course_id}/publish", response_model=CourseResponse)
async def publish_course(
    course_id: uuid.UUID,
    user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
):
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


@router.post("/courses/{course_id}/unpublish", response_model=CourseResponse)
@router.post("/courses/{course_id}/draft", response_model=CourseResponse)
async def unpublish_course(
    course_id: uuid.UUID,
    user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
):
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


@router.delete("/courses/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_course(
    course_id: uuid.UUID,
    user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
):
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
