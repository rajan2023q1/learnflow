# LearnFlow — Course Creation & Management
**Document Type:** Business Requirements Document (Excerpt)
**Feature Area:** Course Creation, Editing, Listing, Deleting, Lifecycle & Access Control
**Stack Context:** FastAPI · React 19 · PostgreSQL 17 · JWT (Bearer)
**Status:** Draft v1.0
**Date:** 2026-08-22

---

## 1. User Stories

### 1.1 Instructor Role & Course Creation

**US-001 — Instructor Role Introduction & Enforcement**
> As a **platform administrator / system guard**,
> I want **instructor-only endpoints to enforce the "instructor" role**,
> so that **learners and unauthenticated users cannot perform authoring operations**.

**US-002 — Course Creation in Draft Status**
> As an **instructor**,
> I want to **create a new course with an initial draft status**,
> so that **I can prepare and refine course metadata before making it visible to students**.

---

### 1.2 Course Editing & Publishing State Machine

**US-003 — Course Metadata Editing**
> As an **instructor**,
> I want to **update the title and description of a course I own**,
> so that **the course information remains accurate and relevant**.

**US-004 — Course Publishing & Draft Transition State Machine**
> As an **instructor**,
> I want to **publish a draft course or revert a published course back to draft**,
> so that **I can control the visibility and lifecycle of my course content**.

---

### 1.3 Course Listing & Discovery

**US-005 — Instructor Course Portfolio Listing**
> As an **instructor**,
> I want to **list all courses created by me (including drafts and published courses)**,
> so that **I can manage my complete teaching portfolio in one place**.

**US-006 — Public & Learner Course Catalog Listing**
> As a **learner or visitor**,
> I want to **view and search all published courses**,
> so that **I can discover and explore available learning opportunities**.

---

### 1.4 Course Deletion & Ownership Security

**US-007 — Course Deletion**
> As an **instructor**,
> I want to **delete a course I own**,
> so that **outdated or unwanted courses are permanently removed from the system**.

**US-008 — Ownership Security & Authorization Guard**
> As the **LearnFlow API**,
> I want to **enforce strict ownership checks on course modification and deletion**,
> so that **instructors cannot modify or delete courses owned by other instructors**.

---

## 2. Acceptance Criteria

### 2.1 Instructor Role & Course Creation

#### US-001 — Instructor Role Introduction & Enforcement

**AC-001-01**
- **Given** a user registered on LearnFlow (default role `["learner"]`)
- **When** they attempt to access any instructor-only endpoint (e.g. `POST /courses`, `PUT /courses/{id}`, `DELETE /courses/{id}`)
- **Then** the API returns HTTP 403 Forbidden with `{"detail": "Instructor role required"}` and the operation is rejected

**AC-001-02**
- **Given** an authenticated user whose JWT `roles` claim includes `"instructor"`
- **When** they request an instructor endpoint
- **Then** the FastAPI `Depends(get_current_user)` role guard validates their role and allows the request to proceed

#### US-002 — Course Creation in Draft Status

**AC-002-01**
- **Given** an authenticated user with the `"instructor"` role
- **When** they send a valid payload (`title`, optional `description`) to `POST /courses`
- **Then** a new record is created in the `courses` table with `status = 'draft'`, `instructor_id` set to the current user's UUID, auto-generated `created_at` and `updated_at` timestamps, and HTTP 201 Created is returned

**AC-002-02**
- **Given** an instructor creates a course with only a `title` (omitting or providing empty `description`)
- **When** `POST /courses` processes the payload
- **Then** the course is successfully created in `draft` status, as draft courses permit missing descriptions during initial creation

---

### 2.2 Course Editing & Publishing State Machine

#### US-003 — Course Metadata Editing

**AC-003-01**
- **Given** an instructor who owns course C
- **When** they submit a `PUT /courses/{id}` or `PATCH /courses/{id}` request with updated `title` or `description`
- **Then** the `courses` record is updated, `updated_at` is set to the current UTC timestamp, and HTTP 200 OK is returned with the updated course object

**AC-003-02**
- **Given** an instructor attempts to edit a course that does not exist
- **When** the request is processed by the API
- **Then** HTTP 404 Not Found is returned with `{"detail": "Course not found"}`

#### US-004 — Course Publishing & Draft Transition State Machine

**AC-004-01**
- **Given** a course in `draft` status owned by the requesting instructor, with non-empty `title` and non-empty `description`
- **When** the instructor sends a request to `POST /courses/{id}/publish`
- **Then** `status` transitions from `draft` to `published`, `updated_at` is updated, and HTTP 200 OK is returned

**AC-004-02**
- **Given** a course in `draft` status missing a `title` or having a blank/whitespace-only `title`
- **When** the instructor attempts to publish the course via `POST /courses/{id}/publish`
- **Then** the transition fails, `status` remains `draft`, and the API returns HTTP 422 Unprocessable Entity with `{"detail": "Cannot publish course without a title"}`

**AC-004-03**
- **Given** a course in `draft` status missing a `description` or having a blank/whitespace-only `description`
- **When** the instructor attempts to publish the course via `POST /courses/{id}/publish`
- **Then** the transition fails, `status` remains `draft`, and the API returns HTTP 422 Unprocessable Entity with `{"detail": "Cannot publish course without a description"}`

**AC-004-04**
- **Given** a course currently in `published` status owned by the requesting instructor
- **When** the instructor sends a request to `POST /courses/{id}/unpublish` (or `POST /courses/{id}/draft`)
- **Then** `status` transitions from `published` back to `draft`, `updated_at` is updated, and HTTP 200 OK is returned

---

### 2.3 Course Listing & Discovery

#### US-005 — Instructor Course Portfolio Listing

**AC-005-01**
- **Given** an authenticated instructor calling `GET /instructor/courses` (or `GET /courses/mine`)
- **When** the request is evaluated
- **Then** the API returns HTTP 200 OK containing an array of all courses (both `draft` and `published`) where `instructor_id` matches the current user's UUID

#### US-006 — Public & Learner Course Catalog Listing

**AC-006-01**
- **Given** any user (unauthenticated visitor, learner, or instructor)
- **When** they issue a `GET /courses` request
- **Then** the API returns HTTP 200 OK containing only courses with `status = 'published'`

**AC-006-02**
- **Given** a learner or unauthenticated visitor requesting `GET /courses/{id}` for a published course
- **When** the request is evaluated
- **Then** HTTP 200 OK is returned with the complete course details

**AC-006-03**
- **Given** a learner or unauthenticated visitor requesting `GET /courses/{id}` for a course in `draft` status
- **When** the request is evaluated
- **Then** HTTP 403 Forbidden (or HTTP 404 Not Found) is returned, preventing unauthorized preview of unpublished content

---

### 2.4 Course Deletion & Ownership Security

#### US-007 — Course Deletion

**AC-007-01**
- **Given** an instructor who owns course C
- **When** they submit `DELETE /courses/{id}`
- **Then** the course record is removed from the database and HTTP 204 No Content (or HTTP 200 OK) is returned

#### US-008 — Ownership Security & Authorization Guard

**AC-008-01**
- **Given** Instructor A (UUID A) and Course C owned by Instructor B (UUID B, where A != B)
- **When** Instructor A attempts to update (`PUT /courses/{C}`), publish/unpublish (`POST /courses/{C}/publish`), or delete (`DELETE /courses/{C}`) Course C
- **Then** the API returns HTTP 403 Forbidden with `{"detail": "You do not have permission to modify this course"}` and no database changes occur

---

## 3. Business Requirements Document — Course Creation & Management Module

### 3.1 Purpose

This section defines the business requirements for the **LearnFlow Course Creation & Management** module (UC-2). The goal is to provide course authoring and catalog management capabilities to instructors, allowing them to create, maintain, publish, and delete educational courses while maintaining strict access controls and content readiness standards.

### 3.2 Business Objectives

| ID | Objective |
|----|-----------|
| BO-1 | Enable self-service course creation and management for accredited platform instructors |
| BO-2 | Guarantee content quality by enforcing publishing rules (mandatory title and description) |
| BO-3 | Protect intellectual property by restricting course editing and deletion strictly to the course owner |
| BO-4 | Provide a publicly accessible catalog of published courses for learners and prospective students |
| BO-5 | Maintain clear separation between learner capabilities and instructor authoring privileges |

### 3.3 Scope

**In scope:**
- Introduction of the `"instructor"` role to LearnFlow's authorization system
- Draft course creation with automatic `draft` initial status
- Course metadata modification (title, description)
- Course publishing state machine (`draft` <-> `published`) with mandatory content validation rules
- Instructor portfolio management (listing owned drafts and published courses)
- Public course catalog browsing (listing and viewing published courses)
- Owner-restricted course deletion

**Out of scope (future phases):**
- Module/Lesson hierarchy creation (UC-3)
- Media/video upload and streaming storage
- Pricing, monetization, and enrollment handling
- Co-authoring / multi-instructor permissions on a single course
- Student course reviews and ratings

### 3.4 Functional Requirements

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-01 | The system shall support an `"instructor"` role distinct from the default `"learner"` role | Must Have |
| FR-02 | The system shall restrict course creation, editing, state changes, and deletion to authenticated users with the `"instructor"` role | Must Have |
| FR-03 | The system shall create new courses in an initial `draft` status assigned to the creating instructor | Must Have |
| FR-04 | The system shall allow course owners to modify course title and description | Must Have |
| FR-05 | The system shall enforce a state transition rule requiring both non-empty `title` and non-empty `description` before a course can transition from `draft` to `published` | Must Have |
| FR-06 | The system shall allow course owners to revert a `published` course back to `draft` status at any time | Must Have |
| FR-07 | The system shall restrict course modification and deletion exclusively to the instructor who created (owns) the course | Must Have |
| FR-08 | The system shall expose a public catalog endpoint returning all published courses to any user | Must Have |
| FR-09 | The system shall allow instructors to list all courses they own, regardless of publish status | Must Have |
| FR-10 | The system shall allow course owners to permanently delete their courses | Must Have |
| FR-11 | The system shall return HTTP 403 Forbidden for any unauthorized access attempt by a learner or non-owner instructor | Must Have |

### 3.5 Non-Functional Requirements

| ID | Requirement | Target |
|----|-------------|--------|
| NFR-01 | Public course catalog query response time (p95) | < 200 ms |
| NFR-02 | Course creation/modification endpoint response time (p95) | < 300 ms |
| NFR-03 | Authorization guard overhead (role + ownership checks) | < 15 ms |
| NFR-04 | System availability for course catalog endpoints | 99.9% uptime |
| NFR-05 | Data integrity — Cascading deletion of course resources | PostgreSQL foreign key constraints |

### 3.6 Data Requirements

#### 3.6.1 Course Entity Field Table

| Field | Type | Nullable | Default | Description / Constraints |
|-------|------|----------|---------|---------------------------|
| `id` | UUID | No | `gen_random_uuid()` | Primary Key |
| `title` | String(255) | No | None | Course title (required non-empty to publish) |
| `description` | Text | Yes | None | Course summary/description (required non-empty to publish) |
| `status` | String(20) | No | `'draft'` | Course state enum (`draft`, `published`) |
| `instructor_id` | UUID | No | None | Foreign Key referencing `users.id` (ON DELETE CASCADE) |
| `created_at` | DateTime | No | `utcnow()` | Timestamp when course record was created |
| `updated_at` | DateTime | No | `utcnow()` | Timestamp when course record was last modified |

#### 3.6.2 Updated Users Entity Role Context

| Entity | Field | Type | Description |
|--------|-------|------|-------------|
| `users` | `roles` | JSON Array | Extended from `["learner"]` to optionally include `"instructor"` (e.g. `["learner", "instructor"]`) |

### 3.7 Dependencies & Assumptions

- **Auth Dependency:** Reuses existing `get_current_user` dependency from `backend/app/deps.py`.
- **Role Assignment:** Initial implementation assumes instructor role is assigned in user profile metadata/roles array. Registration defaults to `["learner"]`.
- **Database Engine:** PostgreSQL 17 with UUID primary key support.
- **ORM & Migrations:** SQLAlchemy mapped models and Alembic migration scripts.

### 3.8 Risks

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Incomplete course published | Medium | High | Automated publishing validation guard (FR-05) rejecting empty title/description |
| Unauthorized course modification by another instructor | Low | High | Strict ownership assertion middleware/guard checking `instructor_id == current_user.id` (FR-07) |
| Learners accessing draft course material | Low | Medium | Strict filtering on public endpoints to query `status = 'published'` only (FR-08) |

---

## 4. Course Edge Cases & State Machine Acceptance Criteria

> **Addendum v1.0 — 2026-08-22**
> This section catalogues edge cases for Course Creation & Management (UC-2), specifying Given/When/Then acceptance criteria, validating FR cross-references, and expected HTTP status codes.

---

### 4.1 Role & Authorization Edge Cases

**EC-001 — Learner attempts to create a course**
*Validates: FR-01, FR-02, FR-11 | Expected HTTP: 403*

- **Given** an authenticated user with `roles = ["learner"]`
- **When** they send `POST /courses` with `{"title": "Python 101"}`
- **Then** the API returns HTTP 403 Forbidden with `{"detail": "Instructor role required"}` and no course is created

---

**EC-002 — Unauthenticated user attempts to create a course**
*Validates: FR-02 | Expected HTTP: 401*

- **Given** an unauthenticated client request without a valid `Authorization` header
- **When** they call `POST /courses`
- **Then** the API returns HTTP 401 Unauthorized

---

**EC-003 — Learner attempts to list instructor portfolio**
*Validates: FR-01, FR-02, FR-11 | Expected HTTP: 403*

- **Given** an authenticated learner
- **When** they call `GET /instructor/courses`
- **Then** the API returns HTTP 403 Forbidden

---

### 4.2 Ownership Edge Cases

**EC-004 — Instructor attempts to edit another instructor's course**
*Validates: FR-07, FR-11 | Expected HTTP: 403*

- **Given** Instructor A owns course C1
- **When** Instructor B (authenticated as instructor) submits `PUT /courses/{C1}` with `{"title": "Hacked Title"}`
- **Then** the API returns HTTP 403 Forbidden and course C1 remains unchanged

---

**EC-005 — Instructor attempts to publish another instructor's course**
*Validates: FR-05, FR-07, FR-11 | Expected HTTP: 403*

- **Given** Instructor A owns draft course C1
- **When** Instructor B submits `POST /courses/{C1}/publish`
- **Then** the API returns HTTP 403 Forbidden and the status of C1 remains `draft`

---

**EC-006 — Instructor attempts to delete another instructor's course**
*Validates: FR-07, FR-10, FR-11 | Expected HTTP: 403*

- **Given** Instructor A owns course C1
- **When** Instructor B submits `DELETE /courses/{C1}`
- **Then** the API returns HTTP 403 Forbidden and course C1 is not deleted

---

### 4.3 State Machine & Content Validation Edge Cases

**EC-007 — Publish draft course with missing/null title**
*Validates: FR-05 | Expected HTTP: 422*

- **Given** a draft course owned by the requesting instructor with `title = null` or `""`
- **When** `POST /courses/{id}/publish` is called
- **Then** the API returns HTTP 422 Unprocessable Entity with `{"detail": "Cannot publish course without a title"}` and state remains `draft`

---

**EC-008 — Publish draft course with missing/null description**
*Validates: FR-05 | Expected HTTP: 422*

- **Given** a draft course owned by the requesting instructor with `description = null` or `""`
- **When** `POST /courses/{id}/publish` is called
- **Then** the API returns HTTP 422 Unprocessable Entity with `{"detail": "Cannot publish course without a description"}` and state remains `draft`

---

**EC-009 — Publish draft course with whitespace-only title or description**
*Validates: FR-05 | Expected HTTP: 422*

- **Given** a draft course with `title = "   "` or `description = "\t\n "`
- **When** `POST /courses/{id}/publish` is called
- **Then** the API trims values, detects blank fields, returns HTTP 422 Unprocessable Entity, and state remains `draft`

---

**EC-010 — Publish draft course with valid title and description**
*Validates: FR-05 | Expected HTTP: 200*

- **Given** a draft course with `title = "FastAPI Masterclass"` and `description = "Comprehensive guide to building APIs with Python and FastAPI."`
- **When** `POST /courses/{id}/publish` is called
- **Then** the API updates `status = 'published'`, updates `updated_at`, and returns HTTP 200 OK

---

**EC-011 — Revert published course to draft**
*Validates: FR-06 | Expected HTTP: 200*

- **Given** a published course owned by the requesting instructor
- **When** `POST /courses/{id}/unpublish` is called
- **Then** the API updates `status = 'draft'`, updates `updated_at`, and returns HTTP 200 OK

---

**EC-012 — Unpublish already draft course (idempotency)**
*Validates: FR-06 | Expected HTTP: 200*

- **Given** a course already in `draft` status
- **When** `POST /courses/{id}/unpublish` is called
- **Then** the API returns HTTP 200 OK with `status = 'draft'` without error

---

### 4.4 Non-Existent & Access Edge Cases

**EC-013 — Operations on non-existent course ID**
*Validates: FR-04, FR-07 | Expected HTTP: 404*

- **Given** a UUID `00000000-0000-0000-0000-000000000000` that does not match any course
- **When** an instructor issues `GET`, `PUT`, `POST /publish`, or `DELETE` on `/courses/00000000-0000-0000-0000-000000000000`
- **Then** the API returns HTTP 404 Not Found with `{"detail": "Course not found"}`

---

**EC-014 — Learner attempts to view draft course details directly**
*Validates: FR-08, FR-11 | Expected HTTP: 403*

- **Given** Course C1 is in `draft` status
- **When** a learner or unauthenticated user calls `GET /courses/{C1}`
- **Then** the API returns HTTP 403 Forbidden (or 404 Not Found) preventing draft content disclosure

---

### 4.5 Edge Case Coverage Matrix

| EC ID | Scenario | HTTP | FR Validated | Test Type |
|-------|----------|------|--------------|-----------|
| EC-001 | Learner attempts course creation | 403 | FR-01, FR-02, FR-11 | Integration |
| EC-002 | Unauthenticated course creation | 401 | FR-02 | Integration |
| EC-003 | Learner attempts instructor listing | 403 | FR-01, FR-02, FR-11 | Integration |
| EC-004 | Non-owner attempts course edit | 403 | FR-07, FR-11 | Integration |
| EC-005 | Non-owner attempts course publish | 403 | FR-05, FR-07, FR-11 | Integration |
| EC-006 | Non-owner attempts course deletion | 403 | FR-07, FR-10, FR-11 | Integration |
| EC-007 | Publish course without title | 422 | FR-05 | Unit / Integration |
| EC-008 | Publish course without description | 422 | FR-05 | Unit / Integration |
| EC-009 | Publish course with whitespace fields | 422 | FR-05 | Unit / Integration |
| EC-010 | Publish course successfully | 200 | FR-05 | Integration |
| EC-011 | Revert published course to draft | 200 | FR-06 | Integration |
| EC-012 | Unpublish draft course (idempotent) | 200 | FR-06 | Integration |
| EC-013 | Operation on non-existent course | 404 | FR-04, FR-07 | Integration |
| EC-014 | Learner views draft course | 403 | FR-08, FR-11 | Integration |

---

*Document Owner: LearnFlow BA Team | Linked Epic: COURSE-001 | Status: Ready for Dev Review*
