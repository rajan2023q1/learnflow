"""End-to-end tests for UC-2 Course Creation and Management endpoints."""

from __future__ import annotations

import uuid
from sqlalchemy import select

from app.database import SessionLocal
from app.models import User
from tests.conftest import GOOD_PASSWORD, register_and_verify


async def make_instructor(email: str) -> None:
    """Promote a registered user to instructor role."""
    async with SessionLocal() as db:
        res = await db.execute(select(User).where(User.email == email))
        user = res.scalar_one()
        user.roles = ["learner", "instructor"]
        await db.commit()


async def get_token(
    client, outbox, email: str, password: str = GOOD_PASSWORD, is_instructor: bool = False
) -> str:
    """Helper to register, verify, grant instructor role if needed, and return access token."""
    await register_and_verify(client, outbox, email, password)
    if is_instructor:
        await make_instructor(email)
    res = await client.post("/auth/login", json={"email": email, "password": password})
    return res.json()["access_token"]


async def get_auth_headers(
    client, outbox, email: str, is_instructor: bool = False
) -> dict[str, str]:
    """Helper returning authorization header dict."""
    token = await get_token(client, outbox, email, is_instructor=is_instructor)
    return {"Authorization": f"Bearer {token}"}


# --- Course Creation (US-001/US-002) ----------------------------------------
async def test_instructor_creates_course_returns_201_draft(client, outbox):
    headers = await get_auth_headers(client, outbox, "inst_create@example.com", is_instructor=True)
    resp = await client.post(
        "/courses",
        json={"title": "Introduction to Python", "description": "Learn basic Python syntax."},
        headers=headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "Introduction to Python"
    assert data["description"] == "Learn basic Python syntax."
    assert data["status"] == "draft"
    assert "id" in data
    assert "instructor_id" in data


async def test_learner_attempts_create_returns_403(client, outbox):
    headers = await get_auth_headers(client, outbox, "learner_create@example.com", is_instructor=False)
    resp = await client.post(
        "/courses",
        json={"title": "Unauthorized Course", "description": "Learner cannot create this."},
        headers=headers,
    )
    assert resp.status_code == 403
    assert resp.json()["detail"] == "Instructor role required"


async def test_unauthenticated_attempts_create_returns_401(client):
    resp = await client.post(
        "/courses",
        json={"title": "Anonymous Course", "description": "No token provided."},
    )
    assert resp.status_code == 401


# --- Course Updates & BOLA Prevention (US-003) ------------------------------
async def test_owner_updates_own_course_returns_200(client, outbox):
    headers = await get_auth_headers(client, outbox, "owner_update@example.com", is_instructor=True)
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
    data = update_resp.json()
    assert data["title"] == "Updated Title"
    assert data["description"] == "Updated Description"


async def test_other_instructor_updates_someone_else_course_returns_403(client, outbox):
    """BOLA Case: An instructor cannot modify another instructor's course."""
    owner_headers = await get_auth_headers(client, outbox, "owner_bola@example.com", is_instructor=True)
    other_headers = await get_auth_headers(client, outbox, "other_bola@example.com", is_instructor=True)

    create_resp = await client.post(
        "/courses",
        json={"title": "Owner's Course", "description": "Owner's Description"},
        headers=owner_headers,
    )
    course_id = create_resp.json()["id"]

    update_resp = await client.put(
        f"/courses/{course_id}",
        json={"title": "Hacked Title", "description": "Hacked Description"},
        headers=other_headers,
    )
    assert update_resp.status_code == 403
    assert update_resp.json()["detail"] == "You do not have permission to modify this course"


# --- Publishing State Machine & Validation (US-004) -----------------------
async def test_publish_valid_draft_returns_200_published(client, outbox):
    headers = await get_auth_headers(client, outbox, "publisher@example.com", is_instructor=True)
    create_resp = await client.post(
        "/courses",
        json={"title": "Valid Course Title", "description": "Valid course description."},
        headers=headers,
    )
    course_id = create_resp.json()["id"]

    pub_resp = await client.post(f"/courses/{course_id}/publish", headers=headers)
    assert pub_resp.status_code == 200
    assert pub_resp.json()["status"] == "published"


async def test_publish_course_with_empty_description_returns_422(client, outbox):
    headers = await get_auth_headers(client, outbox, "empty_desc@example.com", is_instructor=True)
    create_resp = await client.post(
        "/courses",
        json={"title": "No Description Course"},
        headers=headers,
    )
    course_id = create_resp.json()["id"]

    # Attempt to publish without description
    pub_resp = await client.post(f"/courses/{course_id}/publish", headers=headers)
    assert pub_resp.status_code == 422
    assert pub_resp.json()["detail"] == "Cannot publish course without a description"

    # Also test whitespace-only description
    await client.put(
        f"/courses/{course_id}",
        json={"title": "Whitespace Description Course", "description": "   \n\t  "},
        headers=headers,
    )
    pub_resp_ws = await client.post(f"/courses/{course_id}/publish", headers=headers)
    assert pub_resp_ws.status_code == 422


async def test_other_instructor_cannot_publish_course_returns_403(client, outbox):
    owner_headers = await get_auth_headers(client, outbox, "owner_pub@example.com", is_instructor=True)
    other_headers = await get_auth_headers(client, outbox, "other_pub@example.com", is_instructor=True)

    create_resp = await client.post(
        "/courses",
        json={"title": "Course to Publish", "description": "Description"},
        headers=owner_headers,
    )
    course_id = create_resp.json()["id"]

    pub_resp = await client.post(f"/courses/{course_id}/publish", headers=other_headers)
    assert pub_resp.status_code == 403
    assert pub_resp.json()["detail"] == "You do not have permission to modify this course"


# --- Reading Courses & Catalog Access (US-005) ----------------------------
async def test_anyone_can_read_published_course(client, outbox):
    inst_headers = await get_auth_headers(client, outbox, "pub_inst@example.com", is_instructor=True)
    learner_headers = await get_auth_headers(client, outbox, "pub_learner@example.com", is_instructor=False)

    create_resp = await client.post(
        "/courses",
        json={"title": "Public Data Science", "description": "Data Science basics."},
        headers=inst_headers,
    )
    course_id = create_resp.json()["id"]
    await client.post(f"/courses/{course_id}/publish", headers=inst_headers)

    # 1. Unauthenticated reading
    unauth_resp = await client.get(f"/courses/{course_id}")
    assert unauth_resp.status_code == 200
    assert unauth_resp.json()["id"] == course_id

    # 2. Authenticated learner reading
    learner_resp = await client.get(f"/courses/{course_id}", headers=learner_headers)
    assert learner_resp.status_code == 200
    assert learner_resp.json()["id"] == course_id

    # 3. Public catalog list
    cat_resp = await client.get("/courses")
    assert cat_resp.status_code == 200
    catalog = cat_resp.json()
    assert any(c["id"] == course_id for c in catalog)


async def test_learner_cannot_read_draft_course_returns_403(client, outbox):
    inst_headers = await get_auth_headers(client, outbox, "draft_inst@example.com", is_instructor=True)
    learner_headers = await get_auth_headers(client, outbox, "draft_learner@example.com", is_instructor=False)

    create_resp = await client.post(
        "/courses",
        json={"title": "Private Draft", "description": "Under construction."},
        headers=inst_headers,
    )
    course_id = create_resp.json()["id"]

    # Learner viewing draft course -> 403
    read_resp = await client.get(f"/courses/{course_id}", headers=learner_headers)
    assert read_resp.status_code == 403
    assert read_resp.json()["detail"] == "You do not have permission to view this draft course"


# --- Course Deletion & BOLA Prevention (US-006) -----------------------------
async def test_delete_course_by_non_owner_returns_403(client, outbox):
    owner_headers = await get_auth_headers(client, outbox, "owner_del@example.com", is_instructor=True)
    other_headers = await get_auth_headers(client, outbox, "other_del@example.com", is_instructor=True)

    create_resp = await client.post(
        "/courses",
        json={"title": "Course To Delete", "description": "Owner created this."},
        headers=owner_headers,
    )
    course_id = create_resp.json()["id"]

    # Non-owner instructor attempts deletion -> 403
    del_resp = await client.delete(f"/courses/{course_id}", headers=other_headers)
    assert del_resp.status_code == 403
    assert del_resp.json()["detail"] == "You do not have permission to modify this course"


async def test_owner_deletes_course_returns_204(client, outbox):
    headers = await get_auth_headers(client, outbox, "deleter_owner@example.com", is_instructor=True)
    create_resp = await client.post(
        "/courses",
        json={"title": "Temporary Course", "description": "Will be deleted."},
        headers=headers,
    )
    course_id = create_resp.json()["id"]

    del_resp = await client.delete(f"/courses/{course_id}", headers=headers)
    assert del_resp.status_code == 204

    # Verify course is gone -> 404
    get_resp = await client.get(f"/courses/{course_id}", headers=headers)
    assert get_resp.status_code == 404


# --- Additional State & Edge Cases ------------------------------------------
async def test_unpublish_course_returns_to_draft(client, outbox):
    headers = await get_auth_headers(client, outbox, "unpublisher@example.com", is_instructor=True)
    create_resp = await client.post(
        "/courses",
        json={"title": "Toggle Status", "description": "Toggle description."},
        headers=headers,
    )
    course_id = create_resp.json()["id"]
    await client.post(f"/courses/{course_id}/publish", headers=headers)

    unpub_resp = await client.post(f"/courses/{course_id}/unpublish", headers=headers)
    assert unpub_resp.status_code == 200
    assert unpub_resp.json()["status"] == "draft"


async def test_instructor_portfolio_listing(client, outbox):
    headers = await get_auth_headers(client, outbox, "portfolio_inst@example.com", is_instructor=True)
    await client.post(
        "/courses",
        json={"title": "Portfolio Course 1", "description": "Desc 1"},
        headers=headers,
    )
    resp = await client.get("/instructor/courses", headers=headers)
    assert resp.status_code == 200
    assert len(resp.json()) == 1


async def test_non_existent_course_operations_return_404(client, outbox):
    headers = await get_auth_headers(client, outbox, "notfound_inst@example.com", is_instructor=True)
    fake_id = str(uuid.uuid4())

    assert (await client.get(f"/courses/{fake_id}")).status_code == 404
    assert (
        await client.put(
            f"/courses/{fake_id}",
            json={"title": "T", "description": "D"},
            headers=headers,
        )
    ).status_code == 404
    assert (await client.post(f"/courses/{fake_id}/publish", headers=headers)).status_code == 404
    assert (await client.delete(f"/courses/{fake_id}", headers=headers)).status_code == 404
