"""FastAPI router for UC-2 Course Creation & Management endpoints."""

from __future__ import annotations

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db, utcnow
from ..deps import UserContext, get_optional_user, require_instructor
from ..models import Course
from ..schemas import CourseResponse, CreateCoursePayload, UpdateCoursePayload

router = APIRouter(prefix="/courses", tags=["courses"])


@router.post("", response_model=CourseResponse, status_code=status.HTTP_201_CREATED)
async def create_course(
    payload: CreateCoursePayload,
    current_user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> Course:
    course = Course(
        title=payload.title,
        description=payload.description,
        status="draft",
        instructor_id=current_user.id,
    )
    db.add(course)
    await db.commit()
    await db.refresh(course)
    return course


@router.get("", response_model=List[CourseResponse])
async def list_published_courses(
    db: AsyncSession = Depends(get_db),
) -> list[Course]:
    stmt = select(Course).where(Course.status == "published").order_by(Course.created_at.desc())
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/mine", response_model=List[CourseResponse])
async def list_my_courses(
    current_user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> list[Course]:
    stmt = select(Course).where(Course.instructor_id == current_user.id).order_by(Course.created_at.desc())
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/{course_id}", response_model=CourseResponse)
async def get_course(
    course_id: uuid.UUID,
    current_user: UserContext | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> Course:
    stmt = select(Course).where(Course.id == course_id)
    result = await db.execute(stmt)
    course = result.scalar_one_or_none()
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )

    if course.status == "published":
        return course

    if current_user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if course.instructor_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view this draft course",
        )

    return course


@router.put("/{course_id}", response_model=CourseResponse)
async def update_course(
    course_id: uuid.UUID,
    payload: UpdateCoursePayload,
    current_user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> Course:
    stmt = select(Course).where(Course.id == course_id)
    result = await db.execute(stmt)
    course = result.scalar_one_or_none()
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )

    if course.instructor_id != current_user.id:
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


@router.post("/{course_id}/publish", response_model=CourseResponse)
async def publish_course(
    course_id: uuid.UUID,
    current_user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> Course:
    stmt = select(Course).where(Course.id == course_id)
    result = await db.execute(stmt)
    course = result.scalar_one_or_none()
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )

    if course.instructor_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this course",
        )

    if not course.title or not course.title.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cannot publish a course without a title",
        )

    if not course.description or not course.description.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cannot publish a course without a description",
        )

    course.status = "published"
    course.updated_at = utcnow()
    await db.commit()
    await db.refresh(course)
    return course


@router.post("/{course_id}/unpublish", response_model=CourseResponse)
async def unpublish_course(
    course_id: uuid.UUID,
    current_user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> Course:
    stmt = select(Course).where(Course.id == course_id)
    result = await db.execute(stmt)
    course = result.scalar_one_or_none()
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )

    if course.instructor_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this course",
        )

    course.status = "draft"
    course.updated_at = utcnow()
    await db.commit()
    await db.refresh(course)
    return course


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_course(
    course_id: uuid.UUID,
    current_user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> Response:
    stmt = select(Course).where(Course.id == course_id)
    result = await db.execute(stmt)
    course = result.scalar_one_or_none()
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )

    if course.instructor_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this course",
        )

    await db.delete(course)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
