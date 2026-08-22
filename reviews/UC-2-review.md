# UC-2 Code Review: Course Creation & Management

## Executive Summary
- **Verdict:** APPROVE
- **Scope:** UC-2 implementation including endpoints (`/courses`, `/instructor/courses`), models (`Course`), schemas, Alembic migration (`4f0b305fc0fc_add_course_model.py`), and test suite (`test_courses.py`).
- **Test Status:** 124 passed in 30.53s.

## Evaluation Matrix

| Category | Status | Notes |
| :--- | :--- | :--- |
| **Authorization** | Pass | Non-owning instructors cannot modify/publish/delete other courses (403). Learners cannot access instructor endpoints or view draft courses. |
| **UC-1 Auth Reuse** | Pass | Reuses `get_current_user` for `require_instructor`. `get_optional_user` duplicates token decoding logic. |
| **Async Correctness** | Pass | All DB calls use `AsyncSession` with proper `await`. No sync DB sessions or un-awaited coroutines. |
| **Alembic Migration** | Pass | `4f0b305fc0fc_add_course_model.py` creates table `courses` with foreign keys, indexes, and clean downgrade. |
| **Module Layout** | Pass | Strictly follows flat-module structure (`deps.py`, `models.py`, `schemas.py`, `routers/courses.py`). |

---

## Detailed Evaluation Findings

### 1. Code Duplication in `get_optional_user` Dependency
- **File:** [`deps.py`](file:///home/demoaitools/demo/learnflow/backend/app/deps.py#L72-L94)
- **Severity:** Minor
- **Category:** Style / Maintainability
- **Summary:** `get_optional_user` duplicates token parsing, JWT decoding, and DB user lookup from `get_current_user`.
- **Suggestion:** Refactor shared token parsing and user query logic into internal helper functions to prevent duplication.

### 2. Repeated Ownership Assertion in Route Handlers
- **File:** [`courses.py`](file:///home/demoaitools/demo/learnflow/backend/app/routers/courses.py#L94)
- **Severity:** Nit
- **Category:** Style / Maintainability
- **Summary:** Course ownership check (`if course.instructor_id != user.id:`) is copy-pasted across `update_course`, `publish_course`, `unpublish_course`, and `delete_course`.
- **Suggestion:** Consider consolidating course fetch and ownership checks into a reusable dependency or helper function.
