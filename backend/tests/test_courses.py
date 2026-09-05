"""End-to-end tests for UC-2 Course Creation & Management endpoints."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.database import SessionLocal
from app.models import User
from tests.conftest import GOOD_PASSWORD, register_and_verify


async def create_auth_headers(
    client, outbox, email: str, is_instructor: bool = False
) -> dict[str, str]:
    """Helper to register, verify, optionally grant instructor role, log in, and return bearer headers."""
    await register_and_verify(client, outbox, email=email, password=GOOD_PASSWORD)
    if is_instructor:
        async with SessionLocal() as db:
            stmt = select(User).where(User.email == email)
            user = (await db.execute(stmt)).scalar_one()
            user.roles = ["learner", "instructor"]
            await db.commit()

    login_resp = await client.post("/auth/login", json={"email": email, "password": GOOD_PASSWORD})
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# --- Course Creation & Permissions -----------------------------------------
async def test_instructor_creates_course_returns_201_draft(client, outbox):
    headers = await create_auth_headers(client, outbox, "inst_create@example.com", is_instructor=True)
    resp = await client.post(
        "/courses",
        json={"title": "FastAPI 101", "description": "Learn FastAPI from scratch"},
        headers=headers,
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["title"] == "FastAPI 101"
    assert body["description"] == "Learn FastAPI from scratch"
    assert body["status"] == "draft"
    assert "id" in body
    assert "instructor_id" in body


async def test_learner_attempts_create_returns_403(client, outbox):
    headers = await create_auth_headers(client, outbox, "learner_create@example.com", is_instructor=False)
    resp = await client.post(
        "/courses",
        json={"title": "Unallowed Course", "description": "Description"},
        headers=headers,
    )
    assert resp.status_code == 403
    assert resp.json()["detail"] == "Instructor role required"


async def test_unauthenticated_attempts_create_returns_401(client):
    resp = await client.post(
        "/courses",
        json={"title": "Anon Course", "description": "Description"},
    )
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Not authenticated"


# --- Course Updating & Ownership (BOLA) -------------------------------------
async def test_owner_updates_own_course_returns_200(client, outbox):
    headers = await create_auth_headers(client, outbox, "owner_update@example.com", is_instructor=True)
    create_resp = await client.post(
        "/courses",
        json={"title": "Original Title", "description": "Original Description"},
        headers=headers,
    )
    course_id = create_resp.json()["id"]

    update_resp = await client.put(
        f"/courses/{course_id}",
        json={"title": "Updated Title", "description": "Updated Description"},
        headers=headers,
    )
    assert update_resp.status_code == 200
    body = update_resp.json()
    assert body["title"] == "Updated Title"
    assert body["description"] == "Updated Description"


async def test_other_instructor_updates_someone_else_course_returns_403_bola(client, outbox):
    owner_headers = await create_auth_headers(client, outbox, "owner_bola@example.com", is_instructor=True)
    other_headers = await create_auth_headers(client, outbox, "other_bola@example.com", is_instructor=True)

    create_resp = await client.post(
        "/courses",
        json={"title": "Owner's Course", "description": "Owner's Description"},
        headers=owner_headers,
    )
    course_id = create_resp.json()["id"]

    # BOLA check: Other instructor attempts to update owner's course
    update_resp = await client.put(
        f"/courses/{course_id}",
        json={"title": "Tampered Title"},
        headers=other_headers,
    )
    assert update_resp.status_code == 403
    assert update_resp.json()["detail"] == "You do not have permission to modify this course"


# --- Publishing & Validation -----------------------------------------------
async def test_publish_valid_draft_returns_200_published(client, outbox):
    headers = await create_auth_headers(client, outbox, "pub_valid@example.com", is_instructor=True)
    create_resp = await client.post(
        "/courses",
        json={"title": "Valid Draft", "description": "Ready for publishing"},
        headers=headers,
    )
    course_id = create_resp.json()["id"]

    pub_resp = await client.post(f"/courses/{course_id}/publish", headers=headers)
    assert pub_resp.status_code == 200
    body = pub_resp.json()
    assert body["status"] == "published"


async def test_publish_course_with_empty_description_returns_422(client, outbox):
    headers = await create_auth_headers(client, outbox, "pub_nodesc@example.com", is_instructor=True)
    create_resp = await client.post(
        "/courses",
        json={"title": "Valid Title", "description": "Initial Description"},
        headers=headers,
    )
    course_id = create_resp.json()["id"]

    # Clear description with whitespace
    await client.put(
        f"/courses/{course_id}",
        json={"description": "   \n\t "},
        headers=headers,
    )

    pub_resp = await client.post(f"/courses/{course_id}/publish", headers=headers)
    assert pub_resp.status_code == 422
    assert pub_resp.json()["detail"] == "Cannot publish a course without a description"


# --- Course Reading / Public Access -----------------------------------------
async def test_anyone_can_read_published_course(client, outbox):
    owner_headers = await create_auth_headers(client, outbox, "pub_owner@example.com", is_instructor=True)
    learner_headers = await create_auth_headers(client, outbox, "pub_learner@example.com", is_instructor=False)
    other_inst_headers = await create_auth_headers(client, outbox, "pub_otherinst@example.com", is_instructor=True)

    create_resp = await client.post(
        "/courses",
        json={"title": "Public Course", "description": "Everyone can see this"},
        headers=owner_headers,
    )
    course_id = create_resp.json()["id"]
    await client.post(f"/courses/{course_id}/publish", headers=owner_headers)

    # 1. Unauthenticated user GET by ID -> 200
    unauth_resp = await client.get(f"/courses/{course_id}")
    assert unauth_resp.status_code == 200
    assert unauth_resp.json()["id"] == course_id

    # 2. Unauthenticated user GET list -> 200, course in list
    list_resp = await client.get("/courses")
    assert list_resp.status_code == 200
    course_ids = [c["id"] for c in list_resp.json()]
    assert course_id in course_ids

    # 3. Learner GET by ID -> 200
    learner_resp = await client.get(f"/courses/{course_id}", headers=learner_headers)
    assert learner_resp.status_code == 200
    assert learner_resp.json()["id"] == course_id

    # 4. Other instructor GET by ID -> 200
    other_resp = await client.get(f"/courses/{course_id}", headers=other_inst_headers)
    assert other_resp.status_code == 200
    assert other_resp.json()["id"] == course_id


async def test_read_draft_course_permissions(client, outbox):
    owner_headers = await create_auth_headers(client, outbox, "draft_owner@example.com", is_instructor=True)
    other_headers = await create_auth_headers(client, outbox, "draft_other@example.com", is_instructor=True)

    create_resp = await client.post(
        "/courses",
        json={"title": "Private Draft", "description": "Secret content"},
        headers=owner_headers,
    )
    course_id = create_resp.json()["id"]

    # Owner GET draft course -> 200
    owner_resp = await client.get(f"/courses/{course_id}", headers=owner_headers)
    assert owner_resp.status_code == 200

    # Other instructor GET draft course -> 403
    other_resp = await client.get(f"/courses/{course_id}", headers=other_headers)
    assert other_resp.status_code == 403

    # Unauthenticated GET draft course -> 401
    unauth_resp = await client.get(f"/courses/{course_id}")
    assert unauth_resp.status_code == 401


# --- Deletion & Permissions ------------------------------------------------
async def test_delete_course_by_non_owner_returns_403(client, outbox):
    owner_headers = await create_auth_headers(client, outbox, "del_owner@example.com", is_instructor=True)
    other_headers = await create_auth_headers(client, outbox, "del_other@example.com", is_instructor=True)
    learner_headers = await create_auth_headers(client, outbox, "del_learner@example.com", is_instructor=False)

    create_resp = await client.post(
        "/courses",
        json={"title": "Protected Course", "description": "Do not delete"},
        headers=owner_headers,
    )
    course_id = create_resp.json()["id"]

    # Other instructor attempts delete -> 403
    other_del = await client.delete(f"/courses/{course_id}", headers=other_headers)
    assert other_del.status_code == 403

    # Learner attempts delete -> 403
    learner_del = await client.delete(f"/courses/{course_id}", headers=learner_headers)
    assert learner_del.status_code == 403


async def test_owner_deletes_own_course_returns_204(client, outbox):
    headers = await create_auth_headers(client, outbox, "del_own@example.com", is_instructor=True)
    create_resp = await client.post(
        "/courses",
        json={"title": "To Be Deleted", "description": "Disposable course"},
        headers=headers,
    )
    course_id = create_resp.json()["id"]

    del_resp = await client.delete(f"/courses/{course_id}", headers=headers)
    assert del_resp.status_code == 204

    # Verify course no longer exists
    get_resp = await client.get(f"/courses/{course_id}", headers=headers)
    assert get_resp.status_code == 404
