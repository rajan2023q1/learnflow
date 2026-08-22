# UC-2 Security Review: Access Control & Security Findings

## Executive Summary
This report verifies the implementation of authorization, role enforcement, and security practices for UC-2 (Course Creation & Management) against `docs/UC-2-requirements.md`.

---

## 1. Ownership Enforcement
Requirements specify that only the instructor who owns a course (`course.instructor_id == current_user.id`) may modify, publish, unpublish, or delete it, returning `403 Forbidden` for non-owners (`AC-002-02`, `AC-003-03`, `AC-004-02`, `AC-007-02`, `EC-006` through `EC-009`).

Every modifying endpoint in [`backend/app/routers/courses.py`](file:///home/demoaitools/demo/learnflow/backend/app/routers/courses.py) performs this check:

- **Edit Course** (`PATCH /courses/{id}`): Enforced at [line 102](file:///home/demoaitools/demo/learnflow/backend/app/routers/courses.py#L102-L106):
  ```python
  if course.instructor_id != user.id:
      raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have permission to modify this course")
  ```
- **Publish Course** (`POST /courses/{id}/publish`): Enforced at [line 132](file:///home/demoaitools/demo/learnflow/backend/app/routers/courses.py#L132-L136):
  ```python
  if course.instructor_id != user.id:
      raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have permission to modify this course")
  ```
- **Unpublish Course** (`POST /courses/{id}/unpublish`): Enforced at [line 170](file:///home/demoaitools/demo/learnflow/backend/app/routers/courses.py#L170-L174):
  ```python
  if course.instructor_id != user.id:
      raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have permission to modify this course")
  ```
- **Delete Course** (`DELETE /courses/{id}`): Enforced at [line 195](file:///home/demoaitools/demo/learnflow/backend/app/routers/courses.py#L195-L199):
  ```python
  if course.instructor_id != user.id:
      raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have permission to modify this course")
  ```
- **View Draft Course** (`GET /courses/{id}`): Enforced at [line 80](file:///home/demoaitools/demo/learnflow/backend/app/routers/courses.py#L80-L84):
  ```python
  if course.status == "draft":
      if user is None or course.instructor_id != user.id:
          raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have permission to view this draft course")
  ```

**Conclusion:** No modifying endpoints are missing the ownership check.

---

## 2. Role Enforcement
Instructor-only endpoints must reject learners with HTTP `403 Forbidden` (`AC-008-01`).

- **Shared Dependency**: Role enforcement is centralized in [`backend/app/deps.py`](file:///home/demoaitools/demo/learnflow/backend/app/deps.py#L61-L69) via the [`require_instructor`](file:///home/demoaitools/demo/learnflow/backend/app/deps.py#L61-L69) dependency:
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
- **Usage**: All instructor-restricted route handlers in [`courses.py`](file:///home/demoaitools/demo/learnflow/backend/app/routers/courses.py) (`create_course`, `list_my_courses`, `update_course`, `publish_course`, `unpublish_course`, `delete_course`) inject `user: UserContext = Depends(require_instructor)`.

**Conclusion:** Role enforcement is correctly handled via a shared dependency rather than repeated inline logic.

---

## 3. Test Coverage of Security Rules
Evaluation of [`backend/tests/test_courses.py`](file:///home/demoaitools/demo/learnflow/backend/tests/test_courses.py) against the security requirements:

### Rules Covered by Tests:
- **Learner Course Creation Blocked (403)**: `test_learner_attempts_create_403` ([L71-L80](file:///home/demoaitools/demo/learnflow/backend/tests/test_courses.py#L71-L80))
- **Learner Access to `/my-courses` Blocked (403)**: `test_my_courses_restricted_to_instructor` ([L287-L301](file:///home/demoaitools/demo/learnflow/backend/tests/test_courses.py#L287-L301))
- **Learner Course Deletion Blocked (403)**: `test_delete_by_non_owner_403` ([L305-L327](file:///home/demoaitools/demo/learnflow/backend/tests/test_courses.py#L305-L327))
- **Non-Owner Instructor Editing Blocked (403)**: `test_other_instructor_updates_someone_elses_course_403` ([L122-L138](file:///home/demoaitools/demo/learnflow/backend/tests/test_courses.py#L122-L138))
- **Non-Owner Instructor Publishing/Unpublishing Blocked (403)**: `test_non_owner_cannot_publish_or_unpublish_403` ([L224-L244](file:///home/demoaitools/demo/learnflow/backend/tests/test_courses.py#L224-L244))
- **Non-Owner Instructor Deletion Blocked (403)**: `test_delete_by_non_owner_403` ([L305-L327](file:///home/demoaitools/demo/learnflow/backend/tests/test_courses.py#L305-L327))
- **Unauthenticated / Non-Owner Draft Access Blocked (403)**: `test_anyone_can_read_published_course` ([L258-L259](file:///home/demoaitools/demo/learnflow/backend/tests/test_courses.py#L258-L259))

### Rules Missing Direct Test Coverage:
- **Learner `PATCH /courses/{id}` Direct 403 Test (`EC-002`)**: While non-owner instructor editing and learner deletion/creation are tested, there is no explicit test case passing a learner token to `PATCH /courses/{id}`.
- **Learner `POST /courses/{id}/publish` and `unpublish` Direct 403 Test (`EC-003`)**: Non-owner publish/unpublish is tested with `instructor_user_2`, but not explicitly with a `learner_user`.

---

## 4. Dependency Freshness & Vulnerability Scanning

### Dependency Status (`pip list --outdated`):
- **Packages several major versions behind**:
  - `setuptools`: `59.6.0` (Latest: `84.0.0` — **25 major versions behind**)
  - `pip`: `22.0.2` (Latest: `26.2.1` — **4 major versions behind**)
  - `cryptography`: `49.0.0` (Latest: `50.0.0` — 1 major version behind)
- **Other outdated key dependencies**: `fastapi` (`0.138.0` vs `0.141.1`), `starlette` (`1.3.1` vs `1.6.0`), `alembic` (`1.18.4` vs `1.19.1`).

### Vulnerability Scan (`snyk`):
- Executed `snyk test --file=backend/requirements.txt`. The command exited with code 2 (`SNYK-CLI-0000 Failed to test pip project`) due to missing Snyk API authentication / configuration.

---

## 5. Credential & Key Material Audit
`git status --short` inspection revealed the following untracked files/directories:

1. **`keys/` directory (UNTRACKED - HIGH RISK)**:
   - Contains RSA key pair: `keys/test_private.pem` (1704 bytes) and `keys/test_public.pem`.
   - While `backend/keys/` is listed in `.gitignore`, the root-level `keys/` directory is **NOT gitignored**. A `git add .` or `git add keys/` would accidentally commit private RSA keys to version control.
   - **Remediation required**: Add `keys/` to `.gitignore`.
2. **`frontend/.env` (UNTRACKED)**:
   - Contains frontend environment configuration (`VITE_API_BASE_URL`). Verify `.gitignore` rules ensure production credentials in `.env` files are not tracked.
