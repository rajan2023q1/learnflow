"""Tests for UC-2 Course Creation & Management endpoints."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.database import SessionLocal
from app.models import User
from app.jwt_service import create_access_token


async def _get_auth_headers(client, outbox, email, is_instructor=False):
    # Register and verify user
    await client.post(
        "/auth/register",
        json={"email": email, "password": "Str0ng!Pass", "confirm_password": "Str0ng!Pass"},
    )
    if outbox:
        token = outbox[-1].token
        await client.post("/auth/verify-email", json={"token": token})

    # If instructor role required, update user.roles directly in DB
    if is_instructor:
        async with SessionLocal() as db:
            stmt = select(User).where(User.email == email)
            user = (await db.execute(stmt)).scalar_one()
            user.roles = ["learner", "instructor"]
            await db.commit()

    # Login to get access token with updated roles
    login_res = await client.post(
        "/auth/login",
        json={"email": email, "password": "Str0ng!Pass"},
    )
    token = login_res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_learner_blocked_from_instructor_endpoints(client, outbox):
    headers = await _get_auth_headers(client, outbox, "learner@example.com", is_instructor=False)

    # POST /courses
    res = await client.post("/courses", json={"title": "Test", "description": "Desc"}, headers=headers)
    assert res.status_code == 403
    assert res.json()["detail"] == "Instructor role required"

    # GET /courses/mine
    res = await client.get("/courses/mine", headers=headers)
    assert res.status_code == 403
    assert res.json()["detail"] == "Instructor role required"


@pytest.mark.asyncio
async def test_unauthenticated_blocked(client):
    res = await client.post("/courses", json={"title": "Test", "description": "Desc"})
    assert res.status_code == 401
    assert res.json()["detail"] == "Not authenticated"


@pytest.mark.asyncio
async def test_instructor_course_lifecycle(client, outbox):
    inst_headers = await _get_auth_headers(client, outbox, "instructor1@example.com", is_instructor=True)

    # 1. Create course -> defaults to draft
    create_res = await client.post(
        "/courses",
        json={"title": "FastAPI 101", "description": "Intro course"},
        headers=inst_headers,
    )
    assert create_res.status_code == 201
    course_data = create_res.json()
    assert course_data["title"] == "FastAPI 101"
    assert course_data["description"] == "Intro course"
    assert course_data["status"] == "draft"
    course_id = course_data["id"]

    # 2. Check /courses/mine -> contains draft course
    mine_res = await client.get("/courses/mine", headers=inst_headers)
    assert mine_res.status_code == 200
    assert len(mine_res.json()) == 1
    assert mine_res.json()[0]["id"] == course_id

    # 3. Check public /courses -> empty (draft omitted)
    public_res = await client.get("/courses")
    assert public_res.status_code == 200
    assert len(public_res.json()) == 0

    # 4. Get course by ID as owner -> 200 OK
    get_res = await client.get(f"/courses/{course_id}", headers=inst_headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == course_id

    # 5. Update course -> 200 OK
    update_res = await client.put(
        f"/courses/{course_id}",
        json={"title": "FastAPI Advanced"},
        headers=inst_headers,
    )
    assert update_res.status_code == 200
    assert update_res.json()["title"] == "FastAPI Advanced"

    # 6. Publish course -> 200 OK
    pub_res = await client.post(f"/courses/{course_id}/publish", headers=inst_headers)
    assert pub_res.status_code == 200
    assert pub_res.json()["status"] == "published"

    # 7. Check public /courses -> now includes published course
    public_res2 = await client.get("/courses")
    assert public_res2.status_code == 200
    assert len(public_res2.json()) == 1
    assert public_res2.json()[0]["id"] == course_id

    # 8. Unpublish course -> 200 OK
    unpub_res = await client.post(f"/courses/{course_id}/unpublish", headers=inst_headers)
    assert unpub_res.status_code == 200
    assert unpub_res.json()["status"] == "draft"

    # 9. Delete course -> 204 No Content
    del_res = await client.delete(f"/courses/{course_id}", headers=inst_headers)
    assert del_res.status_code == 204

    # 10. Get course by ID after delete -> 404 Not Found
    get_res2 = await client.get(f"/courses/{course_id}", headers=inst_headers)
    assert get_res2.status_code == 404


@pytest.mark.asyncio
async def test_pre_publish_validation(client, outbox):
    inst_headers = await _get_auth_headers(client, outbox, "inst_val@example.com", is_instructor=True)

    # Create course
    c_res = await client.post(
        "/courses",
        json={"title": "Title", "description": "Desc"},
        headers=inst_headers,
    )
    course_id = c_res.json()["id"]

    # Clear title (whitespace) via PUT
    await client.put(f"/courses/{course_id}", json={"title": "   "}, headers=inst_headers)
    pub_res1 = await client.post(f"/courses/{course_id}/publish", headers=inst_headers)
    assert pub_res1.status_code == 422
    assert pub_res1.json()["detail"] == "Cannot publish a course without a title"

    # Restore title, clear description
    await client.put(f"/courses/{course_id}", json={"title": "Valid Title", "description": "  \n\t "}, headers=inst_headers)
    pub_res2 = await client.post(f"/courses/{course_id}/publish", headers=inst_headers)
    assert pub_res2.status_code == 422
    assert pub_res2.json()["detail"] == "Cannot publish a course without a description"


@pytest.mark.asyncio
async def test_course_ownership_enforcement(client, outbox):
    headers_a = await _get_auth_headers(client, outbox, "inst_a@example.com", is_instructor=True)
    headers_b = await _get_auth_headers(client, outbox, "inst_b@example.com", is_instructor=True)

    # Instructor A creates course
    c_res = await client.post(
        "/courses",
        json={"title": "A's Course", "description": "A's Desc"},
        headers=headers_a,
    )
    course_id = c_res.json()["id"]

    # Instructor B tries to view draft -> 403
    get_res = await client.get(f"/courses/{course_id}", headers=headers_b)
    assert get_res.status_code == 403
    assert get_res.json()["detail"] == "You do not have permission to view this draft course"

    # Instructor B tries to update -> 403
    put_res = await client.put(f"/courses/{course_id}", json={"title": "Hacked"}, headers=headers_b)
    assert put_res.status_code == 403
    assert put_res.json()["detail"] == "You do not have permission to modify this course"

    # Instructor B tries to publish -> 403
    pub_res = await client.post(f"/courses/{course_id}/publish", headers=headers_b)
    assert pub_res.status_code == 403
    assert pub_res.json()["detail"] == "You do not have permission to modify this course"

    # Instructor B tries to unpublish -> 403
    unpub_res = await client.post(f"/courses/{course_id}/unpublish", headers=headers_b)
    assert unpub_res.status_code == 403
    assert unpub_res.json()["detail"] == "You do not have permission to modify this course"

    # Instructor B tries to delete -> 403
    del_res = await client.delete(f"/courses/{course_id}", headers=headers_b)
    assert del_res.status_code == 403
    assert del_res.json()["detail"] == "You do not have permission to modify this course"
