# LearnFlow — Course Creation & Management
**Document Type:** Business Requirements Document
**Feature Area:** Course Management, Draft/Publish State Machine, Role-Based Access Control, Course Ownership
**Stack Context:** FastAPI · React 19 · PostgreSQL 17 · JWT (Bearer)
**Status:** Draft v1.0
**Date:** 2026-08-22

---

## 1. User Stories

### 1.1 Course Creation & Draft Management

**US-001 — Create Course as Draft**
> As an **instructor**,
> I want to **create a new course which defaults to draft status**,
> so that **I can build course content incrementally before making it visible to learners**.

**US-002 — Course Initial Metadata Entry**
> As an **instructor**,
> I want to **provide a title and description when creating a course**,
> so that **the course identity and information are initialized in LearnFlow**.

---

### 1.2 Course Editing & Publishing State Machine

**US-003 — Edit Draft Course**
> As an **instructor**,
> I want to **edit the title and description of my draft course**,
> so that **I can update and refine the course information prior to publishing**.

**US-004 — Publish Course**
> As an **instructor**,
> I want to **publish my draft course**,
> so that **it becomes visible and accessible to all learners on LearnFlow**.

**US-005 — Return Course to Draft**
> As an **instructor**,
> I want to **unpublish a published course back to draft status**,
> so that **I can perform major content updates or temporarily hide it from public view**.

**US-006 — Validate Completeness Before Publishing**
> As the **LearnFlow API**,
> I want to **prevent publishing any course that lacks a title or description**,
> so that **incomplete or empty courses are never published to the catalog**.

---

### 1.3 Course Listing & Viewing

**US-007 — Instructor Personal Portfolio Listing**
> As an **instructor**,
> I want to **list all courses I own (both draft and published)**,
> so that **I can manage my complete course portfolio from my dashboard**.

**US-008 — Public Course Catalog Listing**
> As **any user (learner, instructor, or unauthenticated visitor)**,
> I want to **list and view all published courses**,
> so that **I can explore available learning content on the platform**.

**US-009 — Restrict Access to Draft Courses**
> As the **LearnFlow API**,
> I want to **restrict draft course viewing so that only the owner instructor can access draft course details**,
> so that **unpublished work remains private**.

---

### 1.4 Course Deletion & Access Control

**US-010 — Delete Course**
> As an **instructor**,
> I want to **delete a course that I own**,
> so that **I can remove obsolete or unwanted courses from LearnFlow**.

**US-011 — Ownership Enforcement on Modification**
> As the **LearnFlow API**,
> I want to **reject course modification or deletion attempts by non-owners with HTTP 403 Forbidden**,
> so that **instructors cannot alter or delete courses owned by other instructors**.

---

### 1.5 Role-Based Access Control & Instructor Role

**US-012 — Instructor Role Access Control**
> As the **LearnFlow API**,
> I want to **verify that a user possesses the 'instructor' role before granting access to course management endpoints**,
> so that **learners attempting to create or modify courses are blocked with HTTP 403 Forbidden**.

**US-013 — Instructor Role Provisioning**
> As a **learner**,
> I want to **have the 'instructor' role assigned to my account when approved**,
> so that **I can begin creating and managing courses on LearnFlow**.

---

## 2. Acceptance Criteria

### 2.1 Course Creation & Draft Management

#### US-001 — Create Course as Draft

**AC-001-01**
- **Given** an authenticated user with the `instructor` role
- **When** they submit a request to `POST /courses` with valid `title` and `description`
- **Then** a new `courses` record is created with `status = 'draft'`, `instructor_id` set to the user's UUID, auto-generated `id` (UUID), `created_at` timestamp, and `updated_at` timestamp, returning HTTP 201 Created.

**AC-001-02**
- **Given** an authenticated user creating a course
- **When** the course creation request succeeds
- **Then** the initial state of the course is strictly `'draft'`, regardless of any status field passed in the creation request payload.

#### US-002 — Course Initial Metadata Entry

**AC-002-01**
- **Given** an instructor submitting `POST /courses`
- **When** both `title` and `description` are provided as non-empty strings
- **Then** the API persists the course and returns the full `Course` object in the response body.

---

### 2.2 Course Editing & Publishing State Machine

#### US-003 — Edit Draft Course

**AC-003-01**
- **Given** an instructor who owns a course in `draft` status
- **When** they submit a `PUT /courses/{id}` request with updated `title` and/or `description`
- **Then** the course record is updated in PostgreSQL, `updated_at` is updated to the current UTC timestamp, and HTTP 200 OK is returned with the updated course payload.

#### US-004 — Publish Course

**AC-004-01**
- **Given** an instructor who owns a course in `draft` status with a non-empty `title` and non-empty `description`
- **When** they request `POST /courses/{id}/publish`
- **Then** the course `status` changes from `'draft'` to `'published'`, `updated_at` is refreshed, and HTTP 200 OK is returned.

#### US-005 — Return Course to Draft

**AC-005-01**
- **Given** an instructor who owns a course in `published` status
- **When** they request `POST /courses/{id}/unpublish`
- **Then** the course `status` changes from `'published'` to `'draft'`, `updated_at` is refreshed, and HTTP 200 OK is returned. The course is immediately excluded from public catalog listings (`GET /courses`).

#### US-006 — Validate Completeness Before Publishing

**AC-006-01**
- **Given** an instructor attempts to publish a course where `title` is null, empty string `""`, or whitespace-only
- **When** `POST /courses/{id}/publish` is called
- **Then** the API rejects the transition with HTTP 422 Unprocessable Entity and detail `"Cannot publish a course without a title"`, and the course remains in `'draft'` status.

**AC-006-02**
- **Given** an instructor attempts to publish a course where `description` is null, empty string `""`, or whitespace-only
- **When** `POST /courses/{id}/publish` is called
- **Then** the API rejects the transition with HTTP 422 Unprocessable Entity and detail `"Cannot publish a course without a description"`, and the course remains in `'draft'` status.

---

### 2.3 Course Listing & Viewing

#### US-007 — Instructor Personal Portfolio Listing

**AC-007-01**
- **Given** an authenticated user with the `instructor` role
- **When** they call `GET /courses/mine`
- **Then** the API returns HTTP 200 OK with a list of all courses where `instructor_id` matches the calling user's ID, including both `draft` and `published` courses.

#### US-008 — Public Course Catalog Listing

**AC-008-01**
- **Given** any caller (unauthenticated visitor, learner, or instructor)
- **When** they call `GET /courses`
- **Then** the API returns HTTP 200 OK with a list containing ONLY courses with `status = 'published'`. All draft courses are omitted.

#### US-009 — Restrict Access to Draft Courses

**AC-009-01**
- **Given** a course in `draft` status owned by Instructor A
- **When** Learner L or Instructor B calls `GET /courses/{id}`
- **Then** the API returns HTTP 403 Forbidden (or HTTP 404 Not Found), preventing non-owners from inspecting draft content.

**AC-009-02**
- **Given** a course in `draft` status owned by Instructor A
- **When** Instructor A calls `GET /courses/{id}`
- **Then** the API returns HTTP 200 OK with full course details.

---

### 2.4 Course Deletion & Access Control

#### US-010 — Delete Course

**AC-010-01**
- **Given** an instructor who owns a course
- **When** they submit `DELETE /courses/{id}`
- **Then** the course is permanently deleted from PostgreSQL and HTTP 204 No Content is returned.

#### US-011 — Ownership Enforcement on Modification

**AC-011-01**
- **Given** Course C owned by Instructor A (`instructor_id = A`)
- **When** Instructor B (`instructor_id = B`) submits `PUT /courses/{C_id}`, `POST /courses/{C_id}/publish`, `POST /courses/{C_id}/unpublish`, or `DELETE /courses/{C_id}`
- **Then** the API returns HTTP 403 Forbidden with `{"detail": "You do not have permission to modify this course"}` and Course C remains unmodified.

---

### 2.5 Role-Based Access Control & Instructor Role

#### US-012 — Instructor Role Access Control

**AC-012-01**
- **Given** an authenticated user whose JWT `roles` claim is `["learner"]`
- **When** they call any instructor-only endpoint (`POST /courses`, `PUT /courses/{id}`, `DELETE /courses/{id}`, `POST /courses/{id}/publish`, `POST /courses/{id}/unpublish`, `GET /courses/mine`)
- **Then** the FastAPI `Depends(get_current_user)` / authorization guard intercepts the request and returns HTTP 403 Forbidden with `{"detail": "Instructor role required"}`.

#### US-013 — Instructor Role Provisioning

**AC-013-01**
- **Given** a user registered under UC-1 whose `users.roles` array is `["learner"]`
- **When** their record in `users.roles` is updated to include `"instructor"` (e.g. `["learner", "instructor"]`)
- **Then** newly issued JWT access tokens contain `roles: ["learner", "instructor"]`, granting immediate access to all course management endpoints.

---

## 3. Business Requirements Document — Course Creation & Management Module

### 3.1 Purpose

This section defines the business requirements for the **LearnFlow Course Creation & Management** module (UC-2). While UC-1 established core authentication and user identity with the default `learner` role, UC-2 introduces the `instructor` role and enables authorized instructors to create, edit, list, publish/unpublish, and delete courses. It defines the draft-to-published state machine, mandates metadata completeness checks prior to publishing, and enforces strict resource ownership boundaries across all course management endpoints.

### 3.2 Business Objectives

| ID | Objective |
|----|-----------|
| BO-1 | Enable instructors to independently author, refine, and publish educational courses |
| BO-2 | Guarantee platform content quality by preventing publishing of incomplete courses (missing title or description) |
| BO-3 | Enforce strict course ownership boundaries so instructors can only alter or delete their own courses |
| BO-4 | Implement role-based access control (RBAC) preventing learners from invoking course authoring and management operations |
| BO-5 | Deliver clean separation between public course discovery (`published` only) and instructor portfolio management (`draft` + `published`) |

### 3.3 Scope

**In scope:**
- Introduction and enforcement of the `instructor` role (HTTP 403 for `learner` on management endpoints)
- Course creation with default `draft` status
- Course modification (title, description) for owned courses
- Course state machine transitions (`draft` <-> `published`)
- Mandatory pre-publish validation (non-empty title and description required)
- Ownership verification on all course updates, state changes, and deletions (HTTP 403 for non-owners)
- Public course catalog listing endpoint (`GET /courses` — published courses only)
- Instructor portfolio endpoint (`GET /courses/mine` — owned draft and published courses)
- Course deletion by authorized owner

**Out of scope (future use cases):**
- Course curriculum modules, lessons, and video asset management (UC-3)
- Course enrollment, pricing, and payment processing (UC-4)
- Multi-instructor co-authoring or transfer of ownership
- Soft-deletion / archiving workflows

### 3.4 Functional Requirements

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-01 | The system shall allow users with the `instructor` role to create new courses which default to `draft` status | Must Have |
| FR-02 | The system shall restrict course creation, modification, state transition, and deletion endpoints to users possessing the `instructor` role | Must Have |
| FR-03 | The system shall return HTTP 403 Forbidden when a user with only the `learner` role attempts to access instructor-only endpoints | Must Have |
| FR-04 | The system shall enforce course ownership, allowing only the course owner (`instructor_id == current_user.id`) to edit, publish, unpublish, or delete a course | Must Have |
| FR-05 | The system shall return HTTP 403 Forbidden when an instructor attempts to modify or delete a course owned by another instructor | Must Have |
| FR-06 | The system shall support transition of course status between `draft` and `published` (and back to `draft`) | Must Have |
| FR-07 | The system shall reject publishing attempts for courses missing a title or description with HTTP 422 Unprocessable Entity | Must Have |
| FR-08 | The system shall provide a public listing endpoint returning all `published` courses to any caller | Must Have |
| FR-09 | The system shall provide an instructor portfolio endpoint returning all courses (draft and published) owned by the calling instructor | Must Have |
| FR-10 | The system shall reject access to `draft` course details by non-owners with HTTP 403 Forbidden | Must Have |
| FR-11 | The system shall update the `updated_at` timestamp whenever a course's fields or status change | Must Have |

### 3.5 Non-Functional Requirements

| ID | Requirement | Target |
|----|-------------|--------|
| NFR-01 | Public course catalog response time (p95) | < 200 ms |
| NFR-02 | Course creation / modification response time (p95) | < 300 ms |
| NFR-03 | Status state transition execution time | < 150 ms |
| NFR-04 | Authorization check overhead (RBAC + Ownership) | < 10 ms per request |
| NFR-05 | Data integrity constraint | Foreign key `instructor_id -> users.id` with `ON DELETE CASCADE` |
| NFR-06 | Service availability for course browsing | 99.9% uptime |

### 3.6 Data Requirements

#### 3.6.1 Course Entity Field Table

| Field Name | Data Type | Constraints | Description |
|------------|-----------|-------------|-------------|
| `id` | UUID | Primary Key, Default: `uuid4()` | Unique identifier for the course |
| `title` | String | Nullable: False (Non-empty string required for publishing) | Title of the course |
| `description` | Text / String | Nullable: False (Non-empty string required for publishing) | Detailed description of the course content |
| `status` | String / Enum | Enum (`'draft'`, `'published'`), Default: `'draft'`, Nullable: False | Lifecycle state of the course |
| `instructor_id` | UUID | Foreign Key -> `users.id` (ON DELETE CASCADE), Indexed, Nullable: False | ID of the instructor user who owns the course |
| `created_at` | DateTime | Default: `utcnow()`, Nullable: False | UTC timestamp when the course was created |
| `updated_at` | DateTime | Default: `utcnow()`, On Update: `utcnow()`, Nullable: False | UTC timestamp when the course was last updated |

#### 3.6.2 Role Model Specification
- In UC-1, all newly registered accounts have `users.roles = ["learner"]`.
- UC-2 introduces the `"instructor"` role string into the `users.roles` JSON list (e.g. `["learner", "instructor"]` or `["instructor"]`).
- The JWT claims issued by `POST /auth/login` and `POST /auth/refresh` include `roles: string[]`.
- FastAPI route guards evaluate `user.roles` from `Depends(get_current_user)` to authorize access to instructor endpoints.

### 3.7 Dependencies & Assumptions

- **UC-1 Auth Dependency:** UC-2 relies on `get_current_user` in `backend/app/deps.py` for token verification and context extraction.
- **Role Assignment:** Every user today registers as `"learner"`. UC-2 assumes administrative provisioning or designated flows exist to grant `"instructor"` to specific user accounts.
- **Database Engine:** PostgreSQL 17 supporting native UUID and JSON column types.
- **Framework:** FastAPI backend handles RBAC dependencies; React 19 frontend provides the UI for instructor dashboard and public course catalog.

### 3.8 Risks

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Horizontal Privilege Escalation (Instructor modifying another instructor's course) | Medium | High | Strict ownership guard (`instructor_id == current_user.id`) enforced on all update, state change, and delete operations (FR-04, FR-05) |
| Incomplete Course Publishing | Low | Medium | Automated pre-publish validation checking non-empty `title` and `description` (FR-07) |
| Learner Bypass of Instructor Endpoints | Medium | High | Centralized RBAC dependency verifying `"instructor"` role on all course management routes (FR-02, FR-03) |
| Information Leakage of Draft Courses | Low | Medium | Catalog filtering (`status = 'published'`) and non-owner access checks on single-course fetch (FR-08, FR-10) |

---

## 4. Course Management Edge Cases — State Machine, Ownership & Roles

> **Addendum v1.0 — 2026-08-22**
> This section catalogues edge cases across course creation, draft/publish state transitions, resource ownership boundaries, and role-based authorization, assigning each a unique `EC-` identifier.

---

### 4.1 Draft / Publish State Transitions

Scope: `POST /courses/{id}/publish` and `POST /courses/{id}/unpublish` state machine transitions and completeness validations.

---

**EC-001 — Attempt to publish course with missing / empty title**
*Validates: FR-07 | Expected HTTP: 422*

- **Given** Course C owned by Instructor I has `title = ""` or `title = null` and `status = 'draft'`
- **When** Instructor I submits `POST /courses/{id}/publish`
- **Then** the API returns HTTP 422 Unprocessable Entity with `{"detail": "Cannot publish a course without a title"}`, and `status` remains `'draft'`

---

**EC-002 — Attempt to publish course with whitespace-only title**
*Validates: FR-07 | Expected HTTP: 422*

- **Given** Course C owned by Instructor I has `title = "   "` and `status = 'draft'`
- **When** Instructor I submits `POST /courses/{id}/publish`
- **Then** the API trims `title`, evaluates it as empty, returns HTTP 422 Unprocessable Entity, and `status` remains `'draft'`

---

**EC-003 — Attempt to publish course with missing / empty description**
*Validates: FR-07 | Expected HTTP: 422*

- **Given** Course C owned by Instructor I has a valid `title` but `description = ""` or `description = null` and `status = 'draft'`
- **When** Instructor I submits `POST /courses/{id}/publish`
- **Then** the API returns HTTP 422 Unprocessable Entity with `{"detail": "Cannot publish a course without a description"}`, and `status` remains `'draft'`

---

**EC-004 — Attempt to publish course with whitespace-only description**
*Validates: FR-07 | Expected HTTP: 422*

- **Given** Course C owned by Instructor I has a valid `title` but `description = "   \n\t "` and `status = 'draft'`
- **When** Instructor I submits `POST /courses/{id}/publish`
- **Then** the API trims `description`, evaluates it as empty, returns HTTP 422 Unprocessable Entity, and `status` remains `'draft'`

---

**EC-005 — Publish an already published course (idempotent request)**
*Validates: FR-06 | Expected HTTP: 200*

- **Given** Course C owned by Instructor I already has `status = 'published'`
- **When** Instructor I submits `POST /courses/{id}/publish`
- **Then** the API processes the request idempotently, returns HTTP 200 OK with `status = 'published'`, and raises no error

---

**EC-006 — Unpublish an already draft course (idempotent request)**
*Validates: FR-06 | Expected HTTP: 200*

- **Given** Course C owned by Instructor I already has `status = 'draft'`
- **When** Instructor I submits `POST /courses/{id}/unpublish`
- **Then** the API processes the request idempotently, returns HTTP 200 OK with `status = 'draft'`, and raises no error

---

**EC-007 — Successful transition from draft to published**
*Validates: FR-01, FR-06 | Expected HTTP: 200*

- **Given** Course C owned by Instructor I has valid title `"Introduction to FastAPI"` and description `"Learn API development"`, with `status = 'draft'`
- **When** Instructor I submits `POST /courses/{id}/publish`
- **Then** the API updates `status` to `'published'`, refreshes `updated_at`, and returns HTTP 200 OK with the updated course record

---

**EC-008 — Successful transition from published to draft**
*Validates: FR-06, FR-08 | Expected HTTP: 200*

- **Given** Course C owned by Instructor I has `status = 'published'`
- **When** Instructor I submits `POST /courses/{id}/unpublish`
- **Then** the API updates `status` to `'draft'`, refreshes `updated_at`, returns HTTP 200 OK, and Course C is immediately removed from public `GET /courses` catalog calls

---

### 4.2 Course Ownership & Unauthorized Access (403)

Scope: Ownership boundary enforcement across edit, publish, unpublish, and delete actions.

---

**EC-009 — Non-owner instructor attempts to edit another instructor's course**
*Validates: FR-04, FR-05 | Expected HTTP: 403*

- **Given** Course C owned by Instructor A (`instructor_id = A`)
- **When** Instructor B (`instructor_id = B`) submits `PUT /courses/{C_id}` with new title
- **Then** the API returns HTTP 403 Forbidden with `{"detail": "You do not have permission to modify this course"}`, and Course C remains unchanged in PostgreSQL

---

**EC-010 — Non-owner instructor attempts to publish another instructor's course**
*Validates: FR-04, FR-05 | Expected HTTP: 403*

- **Given** Course C owned by Instructor A with `status = 'draft'`
- **When** Instructor B submits `POST /courses/{C_id}/publish`
- **Then** the API returns HTTP 403 Forbidden with `{"detail": "You do not have permission to modify this course"}`, and Course C status remains `'draft'`

---

**EC-011 — Non-owner instructor attempts to unpublish another instructor's course**
*Validates: FR-04, FR-05 | Expected HTTP: 403*

- **Given** Course C owned by Instructor A with `status = 'published'`
- **When** Instructor B submits `POST /courses/{C_id}/unpublish`
- **Then** the API returns HTTP 403 Forbidden with `{"detail": "You do not have permission to modify this course"}`, and Course C status remains `'published'`

---

**EC-012 — Non-owner instructor attempts to delete another instructor's course**
*Validates: FR-04, FR-05 | Expected HTTP: 403*

- **Given** Course C owned by Instructor A
- **When** Instructor B submits `DELETE /courses/{C_id}`
- **Then** the API returns HTTP 403 Forbidden with `{"detail": "You do not have permission to modify this course"}`, and Course C is not deleted from PostgreSQL

---

**EC-013 — Non-owner attempts to view draft course details**
*Validates: FR-09, FR-10 | Expected HTTP: 403*

- **Given** Course C owned by Instructor A with `status = 'draft'`
- **When** Learner L or Instructor B submits `GET /courses/{C_id}`
- **Then** the API returns HTTP 403 Forbidden (or 404 Not Found), preventing non-owners from discovering or inspecting draft course details

---

### 4.3 Instructor Role Enforcement (403 for Learners)

Scope: Access control verification blocking users with only the `learner` role from calling instructor management endpoints.

---

**EC-014 — Learner attempts to create a course**
*Validates: FR-02, FR-03 | Expected HTTP: 403*

- **Given** an authenticated user with `roles = ["learner"]`
- **When** they submit `POST /courses` with `{"title": "My Course", "description": "Course description"}`
- **Then** the authorization dependency rejects the request before business logic execution, returning HTTP 403 Forbidden with `{"detail": "Instructor role required"}`

---

**EC-015 — Learner attempts to update a course**
*Validates: FR-02, FR-03 | Expected HTTP: 403*

- **Given** an authenticated user with `roles = ["learner"]`
- **When** they submit `PUT /courses/{id}`
- **Then** the authorization dependency rejects the request and returns HTTP 403 Forbidden with `{"detail": "Instructor role required"}`

---

**EC-016 — Learner attempts to delete a course**
*Validates: FR-02, FR-03 | Expected HTTP: 403*

- **Given** an authenticated user with `roles = ["learner"]`
- **When** they submit `DELETE /courses/{id}`
- **Then** the authorization dependency rejects the request and returns HTTP 403 Forbidden with `{"detail": "Instructor role required"}`

---

**EC-017 — Learner attempts to publish a course**
*Validates: FR-02, FR-03 | Expected HTTP: 403*

- **Given** an authenticated user with `roles = ["learner"]`
- **When** they submit `POST /courses/{id}/publish`
- **Then** the authorization dependency rejects the request and returns HTTP 403 Forbidden with `{"detail": "Instructor role required"}`

---

**EC-018 — Learner attempts to access instructor personal portfolio (`/courses/mine`)**
*Validates: FR-02, FR-03 | Expected HTTP: 403*

- **Given** an authenticated user with `roles = ["learner"]`
- **When** they submit `GET /courses/mine`
- **Then** the authorization dependency rejects the request and returns HTTP 403 Forbidden with `{"detail": "Instructor role required"}`

---

**EC-019 — Unauthenticated request to instructor-only endpoint**
*Validates: FR-02 | Expected HTTP: 401*

- **Given** an unauthenticated request containing no `Authorization: Bearer` header
- **When** submitting `POST /courses` or `PUT /courses/{id}` or `DELETE /courses/{id}`
- **Then** `get_current_user` raises HTTP 401 Unauthorized before role checks evaluate

---

### 4.4 Edge Case Coverage Matrix

| EC ID | Scenario | HTTP | FR Validated | Test Type |
|-------|----------|------|--------------|-----------|
| EC-001 | Publish course with empty title | 422 | FR-07 | Unit / Integration |
| EC-002 | Publish course with whitespace title | 422 | FR-07 | Unit / Integration |
| EC-003 | Publish course with empty description | 422 | FR-07 | Unit / Integration |
| EC-004 | Publish course with whitespace description | 422 | FR-07 | Unit / Integration |
| EC-005 | Publish already published course | 200 | FR-06 | Integration |
| EC-006 | Unpublish already draft course | 200 | FR-06 | Integration |
| EC-007 | Successful draft -> published transition | 200 | FR-01, FR-06 | Integration |
| EC-008 | Successful published -> draft transition | 200 | FR-06, FR-08 | Integration |
| EC-009 | Non-owner edit course attempt | 403 | FR-04, FR-05 | Integration / Security |
| EC-010 | Non-owner publish course attempt | 403 | FR-04, FR-05 | Integration / Security |
| EC-011 | Non-owner unpublish course attempt | 403 | FR-04, FR-05 | Integration / Security |
| EC-012 | Non-owner delete course attempt | 403 | FR-04, FR-05 | Integration / Security |
| EC-013 | Non-owner view draft course details | 403 | FR-09, FR-10 | Integration / Security |
| EC-014 | Learner create course attempt | 403 | FR-02, FR-03 | Integration / Security |
| EC-015 | Learner update course attempt | 403 | FR-02, FR-03 | Integration / Security |
| EC-016 | Learner delete course attempt | 403 | FR-02, FR-03 | Integration / Security |
| EC-017 | Learner publish course attempt | 403 | FR-02, FR-03 | Integration / Security |
| EC-018 | Learner view portfolio (`/courses/mine`) attempt | 403 | FR-02, FR-03 | Integration / Security |
| EC-019 | Unauthenticated request to instructor endpoint | 401 | FR-02 | Integration |

---

*Addendum Owner: LearnFlow BA Team | Linked Epic: UC-2 / COURSE-001 | Status: Ready for Dev Review*
