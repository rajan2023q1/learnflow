"""Tests for UC-2 Course Creation and Management endpoints.
Validates AC-001 through AC-008 and EC-001 through EC-014."""

from __future__ import annotations

import uuid
import pytest
from sqlalchemy import select
from app.database import SessionLocal
from app.models import User
from .conftest import register_and_verify, GOOD_PASSWORD


async def make_instructor(email: str):
    async with SessionLocal() as db:
        res = await db.execute(select(User).where(User.email == email))
        user = res.scalar_one()
        user.roles = ["learner", "instructor"]
        await db.commit()


async def get_token(client, outbox, email: str, password: str = GOOD_PASSWORD, is_instructor: bool = False):
    await register_and_verify(client, outbox, email, password)
    if is_instructor:
        await make_instructor(email)
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["access_token"]


@pytest.mark.asyncio
async def test_learner_cannot_create_course(client, outbox):
    """EC-001: Learner attempts to create a course -> 403."""
    token = await get_token(client, outbox, "learner1@example.com", is_instructor=False)
    res = await client.post(
        "/courses",
        json={"title": "Python 101", "description": "Intro"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 403
    assert res.json()["detail"] == "Instructor role required"


@pytest.mark.asyncio
async def test_unauthenticated_cannot_create_course(client):
    """EC-002: Unauthenticated user attempts to create a course -> 401."""
    res = await client.post("/courses", json={"title": "Python 101"})
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_learner_cannot_list_portfolio(client, outbox):
    """EC-003: Learner attempts to list instructor portfolio -> 403."""
    token = await get_token(client, outbox, "learner2@example.com", is_instructor=False)
    res = await client.get("/instructor/courses", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 403
    assert res.json()["detail"] == "Instructor role required"


@pytest.mark.asyncio
async def test_instructor_create_and_portfolio(client, outbox):
    """US-002 & AC-005-01: Instructor creates draft course and views portfolio."""
    token = await get_token(client, outbox, "inst1@example.com", is_instructor=True)
    headers = {"Authorization": f"Bearer {token}"}

    create_res = await client.post(
        "/courses",
        json={"title": "FastAPI Basics", "description": "Learn FastAPI"},
        headers=headers,
    )
    assert create_res.status_code == 201
    course_data = create_res.json()
    assert course_data["title"] == "FastAPI Basics"
    assert course_data["status"] == "draft"

    portfolio_res = await client.get("/instructor/courses", headers=headers)
    assert portfolio_res.status_code == 200
    courses = portfolio_res.json()
    assert len(courses) == 1
    assert courses[0]["id"] == course_data["id"]


@pytest.mark.asyncio
async def test_non_owner_cannot_edit_publish_delete(client, outbox):
    """EC-004, EC-005, EC-006: Non-owner instructor cannot modify, publish, or delete."""
    inst1_token = await get_token(client, outbox, "owner@example.com", is_instructor=True)
    inst2_token = await get_token(client, outbox, "other@example.com", is_instructor=True)

    # Owner creates a course
    create_res = await client.post(
        "/courses",
        json={"title": "Owner Course", "description": "Owner Description"},
        headers={"Authorization": f"Bearer {inst1_token}"},
    )
    course_id = create_res.json()["id"]

    other_headers = {"Authorization": f"Bearer {inst2_token}"}

    # EC-004: Edit
    edit_res = await client.put(
        f"/courses/{course_id}",
        json={"title": "Hacked Title", "description": "Hacked Desc"},
        headers=other_headers,
    )
    assert edit_res.status_code == 403
    assert edit_res.json()["detail"] == "You do not have permission to modify this course"

    # EC-005: Publish
    pub_res = await client.post(f"/courses/{course_id}/publish", headers=other_headers)
    assert pub_res.status_code == 403
    assert pub_res.json()["detail"] == "You do not have permission to modify this course"

    # EC-006: Delete
    del_res = await client.delete(f"/courses/{course_id}", headers=other_headers)
    assert del_res.status_code == 403
    assert del_res.json()["detail"] == "You do not have permission to modify this course"


@pytest.mark.asyncio
async def test_publish_validation_rules(client, outbox):
    """EC-007, EC-008, EC-009, EC-010: Publish validation for title and description."""
    token = await get_token(client, outbox, "publisher@example.com", is_instructor=True)
    headers = {"Authorization": f"Bearer {token}"}

    # Create course without description
    res = await client.post("/courses", json={"title": "Course No Desc"}, headers=headers)
    course_id = res.json()["id"]

    # EC-008: Attempt publish without description
    pub_res = await client.post(f"/courses/{course_id}/publish", headers=headers)
    assert pub_res.status_code == 422
    assert pub_res.json()["detail"] == "Cannot publish course without a description"

    # EC-009: Attempt publish with whitespace title/description
    await client.put(
        f"/courses/{course_id}",
        json={"title": "   ", "description": "\t\n "},
        headers=headers,
    )
    pub_res2 = await client.post(f"/courses/{course_id}/publish", headers=headers)
    assert pub_res2.status_code == 422

    # EC-010: Valid title and description -> Publish successful
    await client.put(
        f"/courses/{course_id}",
        json={"title": "Valid Title", "description": "Valid Description"},
        headers=headers,
    )
    pub_res3 = await client.post(f"/courses/{course_id}/publish", headers=headers)
    assert pub_res3.status_code == 200
    assert pub_res3.json()["status"] == "published"


@pytest.mark.asyncio
async def test_unpublish_and_idempotency(client, outbox):
    """EC-011 & EC-012: Revert published to draft, and unpublish draft course."""
    token = await get_token(client, outbox, "unpub@example.com", is_instructor=True)
    headers = {"Authorization": f"Bearer {token}"}

    # Create and publish course
    res = await client.post(
        "/courses",
        json={"title": "Title", "description": "Desc"},
        headers=headers,
    )
    course_id = res.json()["id"]
    await client.post(f"/courses/{course_id}/publish", headers=headers)

    # EC-011: Unpublish
    unpub_res = await client.post(f"/courses/{course_id}/unpublish", headers=headers)
    assert unpub_res.status_code == 200
    assert unpub_res.json()["status"] == "draft"

    # EC-012: Unpublish already draft course (idempotent)
    unpub_res2 = await client.post(f"/courses/{course_id}/unpublish", headers=headers)
    assert unpub_res2.status_code == 200
    assert unpub_res2.json()["status"] == "draft"


@pytest.mark.asyncio
async def test_non_existent_course_operations(client, outbox):
    """EC-013: Operation on non-existent course ID -> 404."""
    token = await get_token(client, outbox, "random@example.com", is_instructor=True)
    headers = {"Authorization": f"Bearer {token}"}
    fake_id = str(uuid.uuid4())

    res_get = await client.get(f"/courses/{fake_id}")
    assert res_get.status_code == 404

    res_put = await client.put(
        f"/courses/{fake_id}",
        json={"title": "T", "description": "D"},
        headers=headers,
    )
    assert res_put.status_code == 404

    res_pub = await client.post(f"/courses/{fake_id}/publish", headers=headers)
    assert res_pub.status_code == 404

    res_del = await client.delete(f"/courses/{fake_id}", headers=headers)
    assert res_del.status_code == 404


@pytest.mark.asyncio
async def test_learner_view_draft_and_public_catalog(client, outbox):
    """EC-014 & AC-006-01: Public catalog shows only published courses; draft details restricted."""
    inst_token = await get_token(client, outbox, "cat_inst@example.com", is_instructor=True)
    learner_token = await get_token(client, outbox, "cat_learner@example.com", is_instructor=False)

    headers_inst = {"Authorization": f"Bearer {inst_token}"}
    headers_learner = {"Authorization": f"Bearer {learner_token}"}

    # Create draft course
    draft_res = await client.post(
        "/courses",
        json={"title": "Draft Course", "description": "Draft Desc"},
        headers=headers_inst,
    )
    draft_id = draft_res.json()["id"]

    # Create and publish course
    pub_res = await client.post(
        "/courses",
        json={"title": "Public Course", "description": "Public Desc"},
        headers=headers_inst,
    )
    pub_id = pub_res.json()["id"]
    await client.post(f"/courses/{pub_id}/publish", headers=headers_inst)

    # Public catalog check: should only return public course
    cat_res = await client.get("/courses")
    assert cat_res.status_code == 200
    catalog = cat_res.json()
    assert len(catalog) == 1
    assert catalog[0]["id"] == pub_id

    # EC-014: Learner views draft course -> 403
    draft_view_res = await client.get(f"/courses/{draft_id}", headers=headers_learner)
    assert draft_view_res.status_code == 403

    # Learner views published course -> 200
    pub_view_res = await client.get(f"/courses/{pub_id}")
    assert pub_view_res.status_code == 200
    assert pub_view_res.json()["id"] == pub_id


@pytest.mark.asyncio
async def test_delete_course_success(client, outbox):
    """AC-007-01: Owner deletes course -> 204 No Content."""
    token = await get_token(client, outbox, "deleter@example.com", is_instructor=True)
    headers = {"Authorization": f"Bearer {token}"}

    res = await client.post(
        "/courses",
        json={"title": "To Delete", "description": "Bye"},
        headers=headers,
    )
    course_id = res.json()["id"]

    del_res = await client.delete(f"/courses/{course_id}", headers=headers)
    assert del_res.status_code == 204

    # Verify course no longer exists
    get_res = await client.get(f"/courses/{course_id}", headers=headers)
    assert get_res.status_code == 404
