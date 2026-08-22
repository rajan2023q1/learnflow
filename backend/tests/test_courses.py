"""Tests for UC-2 Course Creation & Management endpoints."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from app.database import SessionLocal
from app.jwt_service import create_access_token
from app.models import User
from tests.conftest import register_and_verify


@pytest.fixture
async def learner_user(client, outbox):
    email, password = await register_and_verify(client, outbox, email="learner@example.com")
    resp = await client.post("/auth/login", json={"email": email, "password": password})
    data = resp.json()
    return {"token": data["access_token"], "email": email}


@pytest.fixture
async def instructor_user(client, outbox):
    email, password = await register_and_verify(client, outbox, email="instructor1@example.com")
    async with SessionLocal() as db:
        user = (await db.execute(select(User).where(User.email == email))).scalar_one()
        user.roles = ["learner", "instructor"]
        await db.commit()
        user_id = user.id

    token, _ = create_access_token(user_id=user_id, email=email, roles=["learner", "instructor"])
    return {"id": user_id, "token": token, "email": email}


@pytest.fixture
async def instructor_user_2(client, outbox):
    email, password = await register_and_verify(client, outbox, email="instructor2@example.com")
    async with SessionLocal() as db:
        user = (await db.execute(select(User).where(User.email == email))).scalar_one()
        user.roles = ["learner", "instructor"]
        await db.commit()
        user_id = user.id

    token, _ = create_access_token(user_id=user_id, email=email, roles=["learner", "instructor"])
    return {"id": user_id, "token": token, "email": email}


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


# --- Course Creation (US-001, AC-001) ---------------------------------------

async def test_instructor_creates_course_201_status_draft(client, instructor_user):
    """Instructor creates a course -> 201, status is 'draft'."""
    resp = await client.post(
        "/courses",
        json={"title": "Intro to Python", "description": "Basic Python programming"},
        headers=auth_headers(instructor_user["token"]),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "Intro to Python"
    assert data["description"] == "Basic Python programming"
    assert data["status"] == "draft"
    assert data["instructor_id"] == str(instructor_user["id"])


async def test_learner_attempts_create_403(client, learner_user):
    """Learner attempts create -> 403."""
    resp = await client.post(
        "/courses",
        json={"title": "Intro to Python", "description": "Basic Python programming"},
        headers=auth_headers(learner_user["token"]),
    )
    assert resp.status_code == 403
    assert resp.json()["detail"] == "Instructor role required"


async def test_unauthenticated_attempts_create_401(client):
    """Unauthenticated attempts create -> 401."""
    resp = await client.post(
        "/courses",
        json={"title": "Intro to Python", "description": "Basic Python programming"},
    )
    assert resp.status_code == 401


async def test_create_course_empty_title_422(client, instructor_user):
    """Creating a course with empty/whitespace title returns 422."""
    resp = await client.post(
        "/courses",
        json={"title": "   ", "description": "Basic Python programming"},
        headers=auth_headers(instructor_user["token"]),
    )
    assert resp.status_code == 422


# --- Course Editing & BOLA (US-002, AC-002) ----------------------------------

async def test_owner_updates_own_course_200(client, instructor_user):
    """Owner updates own course -> 200."""
    create_resp = await client.post(
        "/courses",
        json={"title": "Old Title", "description": "Old Description"},
        headers=auth_headers(instructor_user["token"]),
    )
    course_id = create_resp.json()["id"]

    patch_resp = await client.patch(
        f"/courses/{course_id}",
        json={"title": "New Title", "description": "New Description"},
        headers=auth_headers(instructor_user["token"]),
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["title"] == "New Title"
    assert patch_resp.json()["description"] == "New Description"


async def test_other_instructor_updates_someone_elses_course_403(client, instructor_user, instructor_user_2):
    """OTHER instructor updates someone else's course -> 403 (BOLA case)."""
    create_resp = await client.post(
        "/courses",
        json={"title": "Course 1", "description": "Desc 1"},
        headers=auth_headers(instructor_user["token"]),
    )
    course_id = create_resp.json()["id"]

    patch_resp = await client.patch(
        f"/courses/{course_id}",
        json={"title": "Hacked Title"},
        headers=auth_headers(instructor_user_2["token"]),
    )
    assert patch_resp.status_code == 403
    assert patch_resp.json()["detail"] == "You do not have permission to modify this course"


async def test_edit_non_existent_course_404(client, instructor_user):
    """Updating a non-existent course returns 404."""
    fake_id = str(uuid.uuid4())
    resp = await client.patch(
        f"/courses/{fake_id}",
        json={"title": "New Title"},
        headers=auth_headers(instructor_user["token"]),
    )
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Course not found"


# --- Publishing & State Machine (US-003, US-004) -----------------------------

async def test_publish_valid_draft_200(client, instructor_user):
    """Publish a valid draft -> 200, status 'published'."""
    create_resp = await client.post(
        "/courses",
        json={"title": "Publishable Title", "description": "Valid description"},
        headers=auth_headers(instructor_user["token"]),
    )
    course_id = create_resp.json()["id"]

    pub_resp = await client.post(
        f"/courses/{course_id}/publish",
        headers=auth_headers(instructor_user["token"]),
    )
    assert pub_resp.status_code == 200
    assert pub_resp.json()["status"] == "published"


async def test_publish_course_empty_description_422(client, instructor_user):
    """Publish a course with empty/missing description -> 422."""
    # Test without description
    create_resp = await client.post(
        "/courses",
        json={"title": "Title Only"},
        headers=auth_headers(instructor_user["token"]),
    )
    course_id = create_resp.json()["id"]

    pub_resp = await client.post(
        f"/courses/{course_id}/publish",
        headers=auth_headers(instructor_user["token"]),
    )
    assert pub_resp.status_code == 422

    # Test with whitespace description
    create_resp2 = await client.post(
        "/courses",
        json={"title": "Title Only", "description": "    "},
        headers=auth_headers(instructor_user["token"]),
    )
    course_id2 = create_resp2.json()["id"]

    pub_resp2 = await client.post(
        f"/courses/{course_id2}/publish",
        headers=auth_headers(instructor_user["token"]),
    )
    assert pub_resp2.status_code == 422


async def test_unpublish_course_200(client, instructor_user):
    """Owner can unpublish a published course back to draft."""
    create_resp = await client.post(
        "/courses",
        json={"title": "Publishable Title", "description": "Valid description"},
        headers=auth_headers(instructor_user["token"]),
    )
    course_id = create_resp.json()["id"]

    await client.post(
        f"/courses/{course_id}/publish",
        headers=auth_headers(instructor_user["token"]),
    )

    unpub_resp = await client.post(
        f"/courses/{course_id}/unpublish",
        headers=auth_headers(instructor_user["token"]),
    )
    assert unpub_resp.status_code == 200
    assert unpub_resp.json()["status"] == "draft"


async def test_non_owner_cannot_publish_or_unpublish_403(client, instructor_user, instructor_user_2):
    """Non-owner instructor cannot publish or unpublish a course -> 403."""
    create_resp = await client.post(
        "/courses",
        json={"title": "Course 1", "description": "Desc 1"},
        headers=auth_headers(instructor_user["token"]),
    )
    course_id = create_resp.json()["id"]

    pub_resp = await client.post(
        f"/courses/{course_id}/publish",
        headers=auth_headers(instructor_user_2["token"]),
    )
    assert pub_resp.status_code == 403

    unpub_resp = await client.post(
        f"/courses/{course_id}/unpublish",
        headers=auth_headers(instructor_user_2["token"]),
    )
    assert unpub_resp.status_code == 403


# --- Reading & Catalog (US-005, US-006) --------------------------------------

async def test_anyone_can_read_published_course(client, instructor_user, learner_user):
    """Anyone (unauthenticated, learner, or another instructor) can read a published course."""
    create_resp = await client.post(
        "/courses",
        json={"title": "Public Course", "description": "Open to everyone"},
        headers=auth_headers(instructor_user["token"]),
    )
    course_id = create_resp.json()["id"]

    # Before publishing, unauthenticated user gets 403
    draft_anon_resp = await client.get(f"/courses/{course_id}")
    assert draft_anon_resp.status_code == 403

    # Publish the course
    await client.post(
        f"/courses/{course_id}/publish",
        headers=auth_headers(instructor_user["token"]),
    )

    # 1. Unauthenticated reading single course
    anon_resp = await client.get(f"/courses/{course_id}")
    assert anon_resp.status_code == 200
    assert anon_resp.json()["title"] == "Public Course"

    # 2. Learner reading single course
    learner_resp = await client.get(
        f"/courses/{course_id}",
        headers=auth_headers(learner_user["token"]),
    )
    assert learner_resp.status_code == 200
    assert learner_resp.json()["title"] == "Public Course"

    # 3. Anyone listing public catalog
    catalog_resp = await client.get("/courses")
    assert catalog_resp.status_code == 200
    published_ids = [c["id"] for c in catalog_resp.json()]
    assert course_id in published_ids


async def test_my_courses_restricted_to_instructor(client, instructor_user, learner_user):
    """GET /courses/my-courses returns owner's courses for instructor, 403 for learner."""
    await client.post(
        "/courses",
        json={"title": "My Course", "description": "Desc"},
        headers=auth_headers(instructor_user["token"]),
    )

    resp_inst = await client.get("/courses/my-courses", headers=auth_headers(instructor_user["token"]))
    assert resp_inst.status_code == 200
    assert len(resp_inst.json()) >= 1

    resp_learner = await client.get("/courses/my-courses", headers=auth_headers(learner_user["token"]))
    assert resp_learner.status_code == 403


# --- Course Deletion (US-007) ------------------------------------------------

async def test_delete_by_non_owner_403(client, instructor_user, instructor_user_2, learner_user):
    """Delete by non-owner (another instructor or a learner) -> 403."""
    create_resp = await client.post(
        "/courses",
        json={"title": "Course To Delete", "description": "Desc"},
        headers=auth_headers(instructor_user["token"]),
    )
    course_id = create_resp.json()["id"]

    # Learner delete attempt -> 403
    del_learner = await client.delete(
        f"/courses/{course_id}",
        headers=auth_headers(learner_user["token"]),
    )
    assert del_learner.status_code == 403

    # Other instructor delete attempt -> 403
    del_other_inst = await client.delete(
        f"/courses/{course_id}",
        headers=auth_headers(instructor_user_2["token"]),
    )
    assert del_other_inst.status_code == 403


async def test_owner_deletes_own_course_204(client, instructor_user):
    """Owner deletes own course -> 204."""
    create_resp = await client.post(
        "/courses",
        json={"title": "Owner Delete Course", "description": "Desc"},
        headers=auth_headers(instructor_user["token"]),
    )
    course_id = create_resp.json()["id"]

    del_owner = await client.delete(
        f"/courses/{course_id}",
        headers=auth_headers(instructor_user["token"]),
    )
    assert del_owner.status_code == 204

    # Subsequent delete is 404
    del_again = await client.delete(
        f"/courses/{course_id}",
        headers=auth_headers(instructor_user["token"]),
    )
    assert del_again.status_code == 404


async def test_invalid_uuid_path_parameter_422(client):
    """Passing invalid UUID format in path returns 422."""
    resp = await client.get("/courses/invalid-uuid-123")
    assert resp.status_code == 422
