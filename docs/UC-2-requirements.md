# LearnFlow — Course Creation & Management
**Document Type:** Business Requirements Document (Excerpt)
**Feature Area:** Course Creation, Editing, Publishing State Machine, Listing, Deletion, & Role-Based Access Control
**Stack Context:** FastAPI · React 19 · PostgreSQL 17 · JWT (Bearer)
**Status:** Draft v1.0
**Date:** 2026-08-22

---

## 1. User Stories

### 1.1 Course Creation

**US-001 — Instructor Course Creation**
> As an **instructor**,
> I want to **create a new course with a title and description**,
> so that **I can start building learning content for my students**.

---

### 1.2 Course Editing & State Management

**US-002 — Course Editing**
> As an **instructor**,
> I want to **edit the title and description of a course I own**,
> so that **I can keep the course details accurate and up to date**.

**US-003 — Course Publishing**
> As an **instructor**,
> I want to **publish a draft course when it has a valid title and description**,
> so that **learners can view and access the course in the catalog**.

**US-004 — Reverting Course to Draft**
> As an **instructor**,
> I want to **unpublish a course and return it to draft status**,
> so that **I can make updates without exposing incomplete content to learners**.

---

### 1.3 Course Listing & Viewing

**US-005 — Instructor Course Listing**
> As an **instructor**,
> I want to **view a list of all courses I have created (both draft and published)**,
> so that **I can manage my teaching materials and course portfolio**.

**US-006 — Public Course Catalog**
> As any **user (learner, visitor, or instructor)**,
> I want to **view published courses**,
> so that **I can discover and explore available educational content**.

---

### 1.4 Course Deletion & Access Control

**US-007 — Course Deletion**
> As an **instructor**,
> I want to **delete a course that I own**,
> so that **I can remove obsolete or unwanted courses from the platform**.

**US-008 — Instructor Role Enforcement**
> As the **LearnFlow System**,
> I want to **restrict course creation and management endpoints to users with the instructor role**,
> so that **learners cannot perform authoring or management actions**.

**US-009 — Course Ownership Control**
> As the **LearnFlow System**,
> I want to **ensure only the instructor who owns a course can edit, publish, unpublish, or delete it**,
> so that **courses are protected against unauthorized modification by non-owners**.

---

## 2. Acceptance Criteria

### 2.1 Course Creation

#### US-001 — Instructor Course Creation

**AC-001-01**
- **Given** an authenticated user with the `instructor` role
- **When** they submit a request to `POST /courses` with a `title` and `description`
- **Then** a new `courses` record is created in PostgreSQL with `status = 'draft'`, `instructor_id` set to the user's UUID, auto-generated `id` (UUID v4), `created_at`, `updated_at`, and HTTP 201 Created is returned with the created course object

**AC-001-02**
- **Given** an authenticated user with only the `learner` role
- **When** they attempt to create a course via `POST /courses`
- **Then** the API returns HTTP 403 Forbidden with `{"detail": "Instructor role required"}` and no course record is created

**AC-001-03**
- **Given** an authenticated instructor
- **When** they submit `POST /courses` with missing or empty `title`
- **Then** the API returns HTTP 422 Unprocessable Entity specifying the validation error on the title field

---

### 2.2 Course Editing & State Management

#### US-002 — Course Editing

**AC-002-01**
- **Given** an authenticated instructor who owns course X (`instructor_id == current_user.id`)
- **When** they submit updated `title` or `description` via `PATCH /courses/{id}`
- **Then** the course record is updated in PostgreSQL, `updated_at` is updated to the current timestamp, and HTTP 200 OK is returned with the updated course details

**AC-002-02**
- **Given** an authenticated instructor who does NOT own course X (`instructor_id != current_user.id`)
- **When** they attempt to edit course X via `PATCH /courses/{id}`
- **Then** the API returns HTTP 403 Forbidden with `{"detail": "You do not have permission to modify this course"}` and no changes are saved

**AC-002-03**
- **Given** an authenticated user with only the `learner` role
- **When** they attempt to edit course X via `PATCH /courses/{id}`
- **Then** the API returns HTTP 403 Forbidden with `{"detail": "Instructor role required"}`

#### US-003 — Course Publishing

**AC-003-01**
- **Given** an authenticated instructor who owns a course in `draft` status with a non-empty title and non-empty description
- **When** they submit a publish request to `POST /courses/{id}/publish`
- **Then** the course status transitions from `draft` to `published`, `updated_at` is updated, and HTTP 200 OK is returned

**AC-003-02**
- **Given** an authenticated instructor who owns a course in `draft` status that has an empty or whitespace-only title or description
- **When** they submit a request to publish the course via `POST /courses/{id}/publish`
- **Then** the transition fails, the API returns HTTP 400 Bad Request (or 422 Unprocessable Entity) with message `"Cannot publish course with missing title or description"`, and status remains `draft`

**AC-003-03**
- **Given** an authenticated instructor who does NOT own course X
- **When** they submit a request to publish course X
- **Then** the API returns HTTP 403 Forbidden and the course status remains unchanged

#### US-004 — Reverting Course to Draft

**AC-004-01**
- **Given** an authenticated instructor who owns a course in `published` status
- **When** they submit an unpublish request to `POST /courses/{id}/unpublish`
- **Then** the course status transitions from `published` back to `draft`, `updated_at` is updated, and HTTP 200 OK is returned

**AC-004-02**
- **Given** an authenticated instructor who does NOT own course X
- **When** they submit a request to unpublish course X
- **Then** the API returns HTTP 403 Forbidden and the status is unchanged

---

### 2.3 Course Listing & Viewing

#### US-005 — Instructor Course Listing

**AC-005-01**
- **Given** an authenticated instructor
- **When** they request their courses via `GET /courses/my-courses`
- **Then** the API returns HTTP 200 OK with a list of all courses where `instructor_id` matches the user's ID, including both `draft` and `published` courses

#### US-006 — Public Course Catalog

**AC-006-01**
- **Given** any user (anonymous visitor, learner, or instructor)
- **When** they call `GET /courses`
- **Then** the API returns HTTP 200 OK containing only courses where `status = 'published'`

**AC-006-02**
- **Given** any user (anonymous visitor, learner, or instructor)
- **When** they request details of a published course via `GET /courses/{id}`
- **Then** the API returns HTTP 200 OK with the course object

**AC-006-03**
- **Given** a learner or non-owner instructor requesting details of a course in `draft` status via `GET /courses/{id}`
- **When** the endpoint evaluates access rights
- **Then** the API returns HTTP 403 Forbidden (or HTTP 404 Not Found) unless the requester is the course's owning instructor

---

### 2.4 Course Deletion & Access Control

#### US-007 — Course Deletion

**AC-007-01**
- **Given** an authenticated instructor who owns course X
- **When** they submit `DELETE /courses/{id}`
- **Then** course X is deleted from PostgreSQL, and HTTP 204 No Content is returned

**AC-007-02**
- **Given** an authenticated instructor who does NOT own course X
- **When** they submit `DELETE /courses/{id}`
- **Then** the API returns HTTP 403 Forbidden and the course is not deleted

**AC-007-03**
- **Given** an authenticated learner
- **When** they submit `DELETE /courses/{id}`
- **Then** the API returns HTTP 403 Forbidden

#### US-008 & US-009 — Role & Ownership Enforcement

**AC-008-01**
- **Given** a user with only the `learner` role attempting to call any instructor-only endpoint (`POST /courses`, `PATCH /courses/{id}`, `POST /courses/{id}/publish`, `POST /courses/{id}/unpublish`, `DELETE /courses/{id}`, `GET /courses/my-courses`)
- **When** the FastAPI `get_current_user` guard or role decorator evaluates the token claims
- **Then** HTTP 403 Forbidden is returned with `{"detail": "Instructor role required"}`

**AC-009-01**
- **Given** an authenticated instructor attempting to modify or manage a course where `course.instructor_id != current_user.id`
- **When** the ownership check is executed
- **Then** HTTP 403 Forbidden is returned with `{"detail": "You do not have permission to modify this course"}`

---

## 3. Business Requirements Document — Course Management Module

### 3.1 Purpose

This section defines the business requirements for the **LearnFlow Course Creation & Management** module (UC-2). The goal is to provide instructors with comprehensive capabilities to create, edit, un/publish, list, and delete courses while enforcing strict role-based access control (RBAC) and ownership boundaries to protect course assets and ensure catalog quality.

### 3.2 Business Objectives

| ID | Objective |
|----|-----------|
| BO-1 | Empower instructors to independently create and manage educational course content |
| BO-2 | Enforce validation controls prior to publishing courses to maintain platform quality |
| BO-3 | Enforce strict authorization boundaries preventing learners and non-owner instructors from modifying courses |
| BO-4 | Provide a public course catalog listing only finalized, published courses to learners and visitors |
| BO-5 | Support flexible content development workflows allowing instructors to toggle course visibility between draft and published states |

### 3.3 Scope

**In scope:**
- Creation of course entities with initial `draft` status
- Editing of course title and description by the owning instructor
- Publish/Draft state machine transitions with publishing validation rules
- Reverting published courses back to draft status
- Instructor-specific course listing (`GET /courses/my-courses`: draft and published)
- Public/Learner course listing (`GET /courses`: published courses only)
- Single course viewing and deletion by the owning instructor
- Introduction of the `instructor` user role alongside `learner`, with RBAC enforcement returning HTTP 403 for learners on instructor endpoints
- Ownership authorization checks returning HTTP 403 for non-owner modification attempts

**Out of scope (future phases):**
- Course modules, lessons, and video content attachment (UC-3+)
- Multi-instructor co-authoring / collaborative permissions
- Course categories, tags, and advanced search filtering
- Course pricing, enrollment, and payment integration

### 3.4 Functional Requirements

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-01 | The system shall introduce the `instructor` role alongside the default `learner` role | Must Have |
| FR-02 | The system shall restrict course creation, modification, un/publishing, and deletion endpoints to authenticated users with the `instructor` role, returning HTTP 403 for learners | Must Have |
| FR-03 | The system shall allow instructors to create a new course, initializing its status to `draft` | Must Have |
| FR-04 | The system shall enforce ownership, allowing only the instructor who created a course (`instructor_id == current_user.id`) to edit, publish, unpublish, or delete it, returning HTTP 403 for non-owners | Must Have |
| FR-05 | The system shall allow owning instructors to edit a course's title and description | Must Have |
| FR-06 | The system shall manage the publish/draft state machine, permitting state transitions between `draft` and `published` | Must Have |
| FR-07 | The system shall reject publishing attempts for courses missing a title or description with HTTP 400/422 | Must Have |
| FR-08 | The system shall allow owning instructors to unpublish a course, returning its status from `published` back to `draft` | Must Have |
| FR-09 | The system shall allow anyone (anonymous, learners, instructors) to view published courses in the public catalog | Must Have |
| FR-10 | The system shall allow instructors to list all courses created by themselves (both draft and published) | Must Have |
| FR-11 | The system shall allow owning instructors to delete a course | Must Have |

### 3.5 Non-Functional Requirements

| ID | Requirement | Target |
|----|-------------|--------|
| NFR-01 | Course creation and edit endpoint response time (p95) | < 300 ms |
| NFR-02 | Public course catalog response time (p95) | < 200 ms |
| NFR-03 | Authorization / ownership check execution overhead | < 10 ms |
| NFR-04 | System availability | 99.9% uptime |
| NFR-05 | Data consistency | Course state transitions must execute atomically within database transactions |

### 3.6 Data Requirements

#### Course Entity Field Table

| Field Name | Type | Constraints / Details |
|------------|------|-----------------------|
| `id` | UUID | Primary key, auto-generated UUID v4 |
| `title` | String | Course title; required for publishing |
| `description` | Text | Course description; required for publishing |
| `status` | String / Enum | Course status: `'draft'` or `'published'`. Default: `'draft'` |
| `instructor_id` | UUID | Foreign key referencing `users.id` (ON DELETE CASCADE) |
| `created_at` | DateTime | Auto-generated timestamp (UTC) at record creation |
| `updated_at` | DateTime | Auto-generated timestamp (UTC), updated on modification |

### 3.7 Dependencies & Assumptions

- **Authentication Module (UC-1):** JWT authentication and `get_current_user` guard are operational and convey user identity and roles (`learner`, `instructor`).
- **Instructor Role:** Today every user registers as `"learner"` only. UC-2 introduces the `"instructor"` role (assigned via DB seeding, administrative grant, or role elevation flow).
- **PostgreSQL 17 & SQLAlchemy:** Alembic migration creates the `courses` table with foreign key reference to `users.id`.
- **Stateless Verification:** Ownership and role verification rely on the user ID embedded in the validated JWT access token.

### 3.8 Risks

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Unauthorized course modification by non-owner instructors | Medium | High | Server-side ownership guard (`course.instructor_id == current_user.id`) on all mutating endpoints returning HTTP 403 |
| Learner attempting instructor operations | High | Medium | Fast-fail JWT role check (`"instructor" in current_user.roles`) returning HTTP 403 before executing business logic |
| Incomplete course published publicly | Low | High | Validation check during state transition to `published` requiring non-blank title and description (FR-07) |
| Deleting a course with active enrollments | Medium | High | Foreign key constraints and cascade/soft-delete policies in future milestones |

---

## 4. Course Edge Cases & Acceptance Criteria

---

### 4.1 Role & Permission Edge Cases

Scope: Endpoints accessed by learners or unauthenticated users attempting instructor-only operations.

---

**EC-001 — Learner attempts course creation**
*Validates: FR-01, FR-02 | Expected HTTP: 403*

- **Given** an authenticated user whose JWT `roles` list contains `["learner"]`
- **When** they submit `POST /courses` with `{"title": "Intro to Python", "description": "Learn basic Python"}`
- **Then** the API returns HTTP 403 Forbidden with `{"detail": "Instructor role required"}` and no record is added to the `courses` table

---

**EC-002 — Learner attempts course editing**
*Validates: FR-02 | Expected HTTP: 403*

- **Given** an existing course owned by an instructor
- **When** a user with the `learner` role submits `PATCH /courses/{id}`
- **Then** the API returns HTTP 403 Forbidden with `{"detail": "Instructor role required"}` and course details remain unmodified

---

**EC-003 — Learner attempts to publish a course**
*Validates: FR-02, FR-06 | Expected HTTP: 403*

- **Given** a course in `draft` status
- **When** a user with the `learner` role submits `POST /courses/{id}/publish`
- **Then** the API returns HTTP 403 Forbidden and the course status remains `draft`

---

**EC-004 — Learner attempts course deletion**
*Validates: FR-02, FR-11 | Expected HTTP: 403*

- **Given** an existing course
- **When** a user with the `learner` role submits `DELETE /courses/{id}`
- **Then** the API returns HTTP 403 Forbidden and the course remains in the database

---

**EC-005 — Learner attempts to access "my-courses" endpoint**
*Validates: FR-02, FR-10 | Expected HTTP: 403*

- **Given** a user with the `learner` role
- **When** they send `GET /courses/my-courses`
- **Then** the API returns HTTP 403 Forbidden with `{"detail": "Instructor role required"}`

---

### 4.2 Ownership & Authorization Edge Cases

Scope: Instructor attempting to modify, publish, unpublish, or delete a course owned by another instructor.

---

**EC-006 — Non-owner instructor attempts to edit a course**
*Validates: FR-04, FR-05 | Expected HTTP: 403*

- **Given** Course A owned by Instructor 1 (`instructor_id = UUID-1`) and an authenticated request from Instructor 2 (`UUID-2`)
- **When** Instructor 2 submits `PATCH /courses/{id_A}` with `{"title": "Hacked Title"}`
- **Then** the API returns HTTP 403 Forbidden with `{"detail": "You do not have permission to modify this course"}` and Course A's title remains unchanged

---

**EC-007 — Non-owner instructor attempts to publish a course**
*Validates: FR-04, FR-06 | Expected HTTP: 403*

- **Given** Course A in `draft` status owned by Instructor 1
- **When** Instructor 2 submits `POST /courses/{id_A}/publish`
- **Then** the API returns HTTP 403 Forbidden and Course A's status remains `draft`

---

**EC-008 — Non-owner instructor attempts to unpublish a course**
*Validates: FR-04, FR-08 | Expected HTTP: 403*

- **Given** Course A in `published` status owned by Instructor 1
- **When** Instructor 2 submits `POST /courses/{id_A}/unpublish`
- **Then** the API returns HTTP 403 Forbidden and Course A's status remains `published`

---

**EC-009 — Non-owner instructor attempts to delete a course**
*Validates: FR-04, FR-11 | Expected HTTP: 403*

- **Given** Course A owned by Instructor 1
- **When** Instructor 2 submits `DELETE /courses/{id_A}`
- **Then** the API returns HTTP 403 Forbidden and Course A is not deleted from PostgreSQL

---

**EC-010 — Non-owner instructor attempts to view a draft course directly**
*Validates: FR-04, FR-09 | Expected HTTP: 403*

- **Given** Course A in `draft` status owned by Instructor 1
- **When** Instructor 2 or a learner sends `GET /courses/{id_A}`
- **Then** the API returns HTTP 403 Forbidden (or HTTP 404 Not Found) preventing unauthorized draft content preview

---

### 4.3 Publish / Draft State Machine Edge Cases

Scope: Validation and state transition rules when publishing or unpublishing courses.

---

**EC-011 — Publish course with missing / empty title**
*Validates: FR-06, FR-07 | Expected HTTP: 400*

- **Given** a draft course owned by Instructor 1 with `title = ""` or `title = null`
- **When** Instructor 1 submits `POST /courses/{id}/publish`
- **Then** the API returns HTTP 400 Bad Request with `{"detail": "Cannot publish course without a title"}`, and status remains `draft`

---

**EC-012 — Publish course with whitespace-only title**
*Validates: FR-06, FR-07 | Expected HTTP: 400*

- **Given** a draft course owned by Instructor 1 with `title = "   "` (whitespace only)
- **When** Instructor 1 submits `POST /courses/{id}/publish`
- **Then** the API trims the title, detects it as empty, and returns HTTP 400 Bad Request — course status remains `draft`

---

**EC-013 — Publish course with missing / empty description**
*Validates: FR-06, FR-07 | Expected HTTP: 400*

- **Given** a draft course owned by Instructor 1 with a valid title but `description = ""` or `description = null`
- **When** Instructor 1 submits `POST /courses/{id}/publish`
- **Then** the API returns HTTP 400 Bad Request with `{"detail": "Cannot publish course without a description"}`, and status remains `draft`

---

**EC-014 — Publish course with whitespace-only description**
*Validates: FR-06, FR-07 | Expected HTTP: 400*

- **Given** a draft course owned by Instructor 1 with a valid title but `description = "   \n\t "`
- **When** Instructor 1 submits `POST /courses/{id}/publish`
- **Then** the API trims the description, detects it as empty, and returns HTTP 400 Bad Request — status remains `draft`

---

**EC-015 — Publish an already published course**
*Validates: FR-06 | Expected HTTP: 200 or 400*

- **Given** a course owned by Instructor 1 that is already in `published` status
- **When** Instructor 1 submits `POST /courses/{id}/publish`
- **Then** the API either safely completes idempotently returning HTTP 200 with `status = "published"` or returns HTTP 400 indicating the course is already published without corrupting state

---

**EC-016 — Unpublish a course that is already in draft status**
*Validates: FR-06, FR-08 | Expected HTTP: 200 or 400*

- **Given** a course owned by Instructor 1 that is already in `draft` status
- **When** Instructor 1 submits `POST /courses/{id}/unpublish`
- **Then** the API either handles the request idempotently returning HTTP 200 with `status = "draft"` or returns HTTP 400 indicating the course is already in draft status

---

**EC-017 — Reverting published course to draft removes it from public catalog**
*Validates: FR-06, FR-08, FR-09 | Expected HTTP: 200*

- **Given** Course A is currently `published` and appears in `GET /courses` catalog
- **When** the owning instructor submits `POST /courses/{id_A}/unpublish`
- **Then** the status changes to `draft`, HTTP 200 is returned, and subsequent `GET /courses` catalog requests no longer list Course A

---

### 4.4 Non-Existent Entities & Payload Validation

Scope: Operations on invalid UUIDs or non-existent course records.

---

**EC-018 — Modify non-existent course ID**
*Validates: FR-04, FR-05 | Expected HTTP: 404*

- **Given** a random, non-existent UUID (`00000000-0000-0000-0000-000000000000`)
- **When** an instructor submits `PATCH /courses/00000000-0000-0000-0000-000000000000`
- **Then** the API returns HTTP 404 Not Found with `{"detail": "Course not found"}`

---

**EC-019 — Delete non-existent course ID**
*Validates: FR-11 | Expected HTTP: 404*

- **Given** a non-existent course UUID
- **When** an instructor submits `DELETE /courses/00000000-0000-0000-0000-000000000000`
- **Then** the API returns HTTP 404 Not Found with `{"detail": "Course not found"}`

---

**EC-020 — Invalid UUID path parameter**
*Validates: FR-03, FR-05 | Expected HTTP: 422*

- **Given** an invalid UUID format in the URL path (e.g. `GET /courses/invalid-uuid-123`)
- **When** the FastAPI router validates the path parameter
- **Then** HTTP 422 Unprocessable Entity is returned before touching the database

---

### 4.5 Edge Case Coverage Matrix

| EC ID | Scenario | HTTP | FR Validated | Test Type |
|-------|----------|------|--------------|-----------|
| EC-001 | Learner attempts course creation | 403 | FR-01, FR-02 | Integration |
| EC-002 | Learner attempts course editing | 403 | FR-02 | Integration |
| EC-003 | Learner attempts course publishing | 403 | FR-02, FR-06 | Integration |
| EC-004 | Learner attempts course deletion | 403 | FR-02, FR-11 | Integration |
| EC-005 | Learner accesses my-courses | 403 | FR-02, FR-10 | Integration |
| EC-006 | Non-owner instructor edits course | 403 | FR-04, FR-05 | Integration |
| EC-007 | Non-owner instructor publishes course | 403 | FR-04, FR-06 | Integration |
| EC-008 | Non-owner instructor unpublishes course | 403 | FR-04, FR-08 | Integration |
| EC-009 | Non-owner instructor deletes course | 403 | FR-04, FR-11 | Integration |
| EC-010 | Non-owner views draft course | 403/404 | FR-04, FR-09 | Integration |
| EC-011 | Publish course with missing/empty title | 400 | FR-06, FR-07 | Unit / Integration |
| EC-012 | Publish course with whitespace title | 400 | FR-06, FR-07 | Unit / Integration |
| EC-013 | Publish course with missing/empty description | 400 | FR-06, FR-07 | Unit / Integration |
| EC-014 | Publish course with whitespace description | 400 | FR-06, FR-07 | Unit / Integration |
| EC-015 | Publish already published course | 200 / 400 | FR-06 | Integration |
| EC-016 | Unpublish already draft course | 200 / 400 | FR-06, FR-08 | Integration |
| EC-017 | Unpublish removes course from catalog | 200 | FR-06, FR-08, FR-09 | Integration / E2E |
| EC-018 | Modify non-existent course ID | 404 | FR-04, FR-05 | Integration |
| EC-019 | Delete non-existent course ID | 404 | FR-11 | Integration |
| EC-020 | Invalid UUID path parameter | 422 | FR-03, FR-05 | Unit |
