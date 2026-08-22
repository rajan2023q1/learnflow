# Security & Access Control Review: UC-2 (Course Creation & Management)

## 1. Ownership Enforcement

The requirements in `docs/UC-2-requirements.md` (FR-07, AC-008-01) specify that only the instructor who owns a course may modify or delete it, and any unauthorized attempt by another user or non-owning instructor must return HTTP 403 Forbidden with `{"detail": "You do not have permission to modify this course"}` (or for draft views, `{"detail": "You do not have permission to view this draft course"}`).

Review of `backend/app/routers/courses.py` confirms that each modifying endpoint and restricted view endpoint explicitly performs an ownership check against `user.id`:

* **`PUT /courses/{course_id}` / `PATCH /courses/{course_id}` (`update_course`)**:
  * Line 95:
    ```python
    if course.instructor_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this course",
        )
    ```
* **`POST /courses/{course_id}/publish` (`publish_course`)**:
  * Line 122:
    ```python
    if course.instructor_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this course",
        )
    ```
* **`POST /courses/{course_id}/unpublish` / `POST /courses/{course_id}/draft` (`unpublish_course`)**:
  * Line 160:
    ```python
    if course.instructor_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this course",
        )
    ```
* **`DELETE /courses/{course_id}` (`delete_course`)**:
  * Line 183:
    ```python
    if course.instructor_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this course",
        )
    ```
* **`GET /courses/{course_id}` (`get_course` - Draft view restriction)**:
  * Line 71:
    ```python
    if course.status == "draft":
        if user is None or course.instructor_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to view this draft course",
            )
    ```

**Findings:** No modifying endpoints are missing the ownership check.

---

## 2. Role Enforcement

The requirement specifies that instructor-only endpoints must reject learners with HTTP 403 Forbidden (`{"detail": "Instructor role required"}`).

* **Shared Dependency Location:** The role check lives in `require_instructor` within `backend/app/deps.py`:
  * Lines 61–68:
    ```python
    async def require_instructor(
        current_user: UserContext = Depends(get_current_user),
    ) -> UserContext:
        if "instructor" not in current_user.roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Instructor role required",
            )
        return current_user
    ```
* **Usage across handlers:** Handlers in `backend/app/routers/courses.py` invoke `Depends(require_instructor)` rather than duplicating role check logic inside individual route handlers:
  * `create_course` (Line 24)
  * `list_instructor_courses` (Line 50)
  * `update_course` (Line 84)
  * `publish_course` (Line 111)
  * `unpublish_course` (Line 149)
  * `delete_course` (Line 175)

**Findings:** Role enforcement is centralized in a shared FastAPI dependency (`require_instructor`) and correctly rejects learners with HTTP 403 Forbidden.

---

## 3. Test Coverage of Ownership & Role Rules

Reviewing `backend/tests/test_courses.py` against the requirements and edge cases in `docs/UC-2-requirements.md`:

### Covered Rules & Edge Cases in `test_courses.py`:
1. **Learner attempts to create a course (403):** Tested in `test_learner_attempts_create_course_403` (EC-001).
2. **Unauthenticated attempts to create a course (401):** Tested in `test_unauthenticated_attempts_create_course_401` (EC-002).
3. **Instructor portfolio listing (`/instructor/courses` & `/courses/mine`):** Tested in `test_instructor_portfolio_endpoint` (AC-005-01).
4. **Non-owner instructor attempts to edit another instructor's course (403 BOLA check):** Tested in `test_other_instructor_updates_someone_elses_course_403` (EC-004).
5. **Non-owner instructor attempts to delete another instructor's course (403):** Tested in `test_delete_by_non_owner_403` (EC-006).
6. **Learner / Unauthenticated view draft course (403):** Tested in `test_draft_course_restricted_from_others` (EC-014).
7. **Publishing state machine & validation (200 / 422):** Tested in `test_publish_valid_draft_course_200_published` and `test_publish_course_with_empty_description_422` (EC-007, EC-008, EC-009, EC-010).
8. **Unpublishing state machine & idempotency (200):** Tested in `test_unpublish_course_success_and_idempotency` (EC-011, EC-012).
9. **Operations on non-existent course ID (404):** Tested in `test_non_existent_course_operations_404` (EC-013).

### Uncovered Rules / Missing Test Cases:
1. **EC-003 — Learner attempts to list instructor portfolio:** There is no explicit test verifying that a learner calling `GET /instructor/courses` or `GET /courses/mine` receives HTTP 403 Forbidden.
2. **EC-005 — Non-owner instructor attempts to publish another instructor's course:** While updating (`PUT`) and deleting (`DELETE`) by a non-owner are tested, attempting `POST /courses/{id}/publish` or `POST /courses/{id}/unpublish` by a non-owning instructor lacks a direct test case in `test_courses.py`.

---

## 4. Dependency Freshness & Vulnerability Scan

### Outdated Packages Analysis (`backend/.venv/bin/python -m pip list --outdated`)
* **Major versions behind:**
  * `pip`: Installed `22.0.2`, Latest `26.2.1` (4 major versions behind)
  * `setuptools`: Installed `59.6.0`, Latest `84.0.0` (25 major versions behind)
* **Minor/Patch updates available:**
  * `fastapi`: `0.138.0` -> `0.141.1`
  * `starlette`: `1.3.1` -> `1.6.0`
  * `cryptography`: `49.0.0` -> `50.0.0`
  * `SQLAlchemy`: `2.0.51` -> `2.0.52`
  * `alembic`: `1.18.4` -> `1.19.1`

### Snyk Vulnerability Scan (`snyk test --file=backend/requirements.txt`)
* Running `snyk test` returned `Unspecified Error (SNYK-CLI-0000: Failed to test pip project)`. Snyk CLI requires external authentication or a supported manifest environment to complete scans offline.

---

## 5. Uncommitted Credentials and Keys Inspection

Running `git status --short` revealed untracked files in the working tree:
* `frontend/.env` (Contains `VITE_API_BASE_URL=http://localhost:8000`)
* `keys/` directory:
  * `keys/test_private.pem` (RSA Private Key)
  * `keys/test_public.pem` (RSA Public Key)
* `reviews/UC-2-review.md`

**Flagged Sensitive Material:**
* **`keys/test_private.pem`**: RSA Private Key present in untracked `keys/` directory. Even if intended for local testing, private key material should never be committed to git or left unignored in repository directories. Ensure `keys/` is added to `.gitignore` or removed before committing changes.
