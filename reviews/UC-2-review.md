# UC-2 Code Review: Course Creation & Management

**Verdict**: Request Changes
**Date**: 2026-08-29

---

## Executive Summary

A comprehensive code review was conducted for the implementation of **UC-2 (Course Creation & Management)** across the LearnFlow codebase. The implementation provides a solid foundation with full test coverage (119 passing tests), correct async usage, valid Alembic migration scripts, and proper role-based and ownership-based authorization controls.

However, a minor defect/rule violation was identified regarding the reuse of UC-1 authentication logic in `backend/app/deps.py`.

---

## Detailed Review Areas

### 1. Authorization Controls
- **Non-owning Instructor Modifications**: Non-owning instructors **cannot** modify or view another instructor's draft courses. All modification endpoints (`PUT /courses/{id}`, `POST /courses/{id}/publish`, `POST /courses/{id}/unpublish`, `DELETE /courses/{id}`) explicitly enforce `course.instructor_id == current_user.id` and return `403 Forbidden` otherwise. Tested in [`test_courses.py`](file:///home/demoaitools/demo/learnflow/backend/tests/test_courses.py#L157-L190).
- **Learner Endpoint Restrictions**: Learners **cannot** reach instructor-only endpoints. The `require_instructor` dependency in [`deps.py`](file:///home/demoaitools/demo/learnflow/backend/app/deps.py#L61-L69) verifies `"instructor" in current_user.roles` and returns `403 Forbidden` if absent. Endpoints `POST /courses` and `GET /courses/mine` are properly guarded. Tested in [`test_courses.py`](file:///home/demoaitools/demo/learnflow/backend/tests/test_courses.py#L41-L52).
- **Dependency vs Handler Pattern**: Role enforcement (`require_instructor`) is implemented cleanly as a reusable FastAPI dependency. Entity ownership checks are correctly situated in handlers post database fetch where entity context is available.

### 2. UC-1 Auth Reuse
- **`require_instructor`**: Correctly reuses `get_current_user` dependency via `Depends(get_current_user)`.
- **`get_optional_user` (Defect)**: Reimplements access token decoding (`decode_access_token`), error handling, and `User` database querying manually in [`deps.py:L72-L93`](file:///home/demoaitools/demo/learnflow/backend/app/deps.py#L72-L93) rather than delegating to `get_current_user`. This violates the project rule in `AGENTS.md`: *"Reuse the existing auth dependency `get_current_user` from `backend/app/deps.py`. Do NOT write new authentication."*

### 3. Async Correctness
- All database operations in [`courses.py`](file:///home/demoaitools/demo/learnflow/backend/app/routers/courses.py) and [`deps.py`](file:///home/demoaitools/demo/learnflow/backend/app/deps.py) use async calls (`await db.execute(...)`, `await db.commit()`, `await db.refresh(...)`, `await db.delete(...)`) on `AsyncSession`.
- No synchronous ORM session calls or missing `await` statements were found.

### 4. Database & Alembic Migration
- The Alembic migration [`bc9e35dc2234_add_course_model.py`](file:///home/demoaitools/demo/learnflow/backend/migrations/versions/bc9e35dc2234_add_course_model.py) correctly generates the `courses` table with:
  - Columns: `id` (UUID), `title` (VARCHAR 255), `description` (TEXT), `status` (VARCHAR 20), `instructor_id` (UUID), `created_at`, `updated_at`.
  - Constraints: Primary Key on `id`, Foreign Key `courses.instructor_id` -> `users.id` with `ON DELETE CASCADE`.
  - Indexes: `ix_courses_status` and `ix_courses_instructor_id`.
- The migration is non-empty and handles both `upgrade()` and `downgrade()` cleanly.

### 5. Module Layout Adherence
- Follows the existing flat-module architecture:
  - Router: [`backend/app/routers/courses.py`](file:///home/demoaitools/demo/learnflow/backend/app/routers/courses.py)
  - Models: [`backend/app/models.py`](file:///home/demoaitools/demo/learnflow/backend/app/models.py#L35-L51)
  - Schemas: [`backend/app/schemas.py`](file:///home/demoaitools/demo/learnflow/backend/app/schemas.py#L108-L128)
  - Dependencies: [`backend/app/deps.py`](file:///home/demoaitools/demo/learnflow/backend/app/deps.py#L61-L93)
  - Tests: [`backend/tests/test_courses.py`](file:///home/demoaitools/demo/learnflow/backend/tests/test_courses.py)

---

## Findings Summary

| ID | File | Line | Severity | Category | Summary |
|---|---|---|---|---|---|
| FIND-01 | `backend/app/deps.py` | 72 | minor | style | `get_optional_user` partially reimplements authentication logic instead of reusing `get_current_user`. |

### Detailed Findings

#### FIND-01: `get_optional_user` Reimplements Auth Logic
- **File**: [`backend/app/deps.py:L72-L93`](file:///home/demoaitools/demo/learnflow/backend/app/deps.py#L72-L93)
- **Severity**: Minor
- **Category**: style / authorization
- **Description**: `get_optional_user` manually decodes the Bearer token, handles PyJWT exceptions, extracts the UUID `sub`, and queries the database for `User`. This duplicates logic from `get_current_user` instead of calling `get_current_user` and catching authentication exceptions.
- **Recommendation**: Refactor `get_optional_user` to invoke `get_current_user` directly, swallowing `HTTPException` (and returning `None`) when authentication fails.
