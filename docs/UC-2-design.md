# LearnFlow — UC-2 Technical Design Specification
**Document Type:** Technical Design Specification  
**Feature Area:** Course Creation, Editing, Listing, Deleting, Lifecycle & Access Control (UC-2)  
**Stack Context:** FastAPI · SQLAlchemy · React 19 · TypeScript · Tailwind CSS  
**Requirements Ref:** [docs/UC-2-requirements.md](file:///home/demoaitools/demo/learnflow/docs/UC-2-requirements.md)  
**Status:** Draft v1.0  
**Date:** 2026-08-22  

---

## 1. API Contract

All endpoints follow the LearnFlow standard response structure. Errors return standard FastAPI JSON payloads (`{"detail": "..."}` or validation arrays). Authenticated endpoints expect a Bearer access token in the `Authorization` header.

### 1.1 Endpoint Overview

| Method | Path | Auth Required | Request Body | Response Body | Error Codes |
|--------|------|---------------|--------------|---------------|-------------|
| `POST` | `/courses` | Bearer (Instructor) | `CreateCourseRequest` | `201 Created` (`CourseResponse`) | `401`, `403`, `422` |
| `GET` | `/courses` | None (Public) | None | `200 OK` (`List[CourseResponse]`) | None |
| `GET` | `/courses/{id}` | Optional (Public for Published) | None | `200 OK` (`CourseResponse`) | `403`, `404` |
| `GET` | `/instructor/courses` | Bearer (Instructor) | None | `200 OK` (`List[CourseResponse]`) | `401`, `403` |
| `PUT` | `/courses/{id}` | Bearer (Instructor + Owner) | `UpdateCourseRequest` | `200 OK` (`CourseResponse`) | `401`, `403`, `404`, `422` |
| `POST` | `/courses/{id}/publish` | Bearer (Instructor + Owner) | None | `200 OK` (`CourseResponse`) | `401`, `403`, `404`, `422` |
| `POST` | `/courses/{id}/unpublish` | Bearer (Instructor + Owner) | None | `200 OK` (`CourseResponse`) | `401`, `403`, `404` |
| `DELETE` | `/courses/{id}` | Bearer (Instructor + Owner) | None | `204 No Content` | `401`, `403`, `404` |

---

### 1.2 Request and Response Schemas

#### Common `CourseResponse` Schema
```json
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "title": "FastAPI & React Architecture",
  "description": "Comprehensive guide to building fullstack web applications.",
  "status": "draft",
  "instructor_id": "c1a2b3c4-d5e6-7f8a-9b0c-1d2e3f4a5b6c",
  "created_at": "2026-08-22T17:00:00Z",
  "updated_at": "2026-08-22T17:00:00Z"
}
```

#### 1. Create Course (`POST /courses`)
* **Auth Required:** `Bearer JWT` (Role: `"instructor"`)
* **Request Body (`CreateCourseRequest`):**
  ```json
  {
    "title": "FastAPI & React Architecture",
    "description": "Comprehensive guide to building fullstack web applications."
  }
  ```
  *(Note: `description` is optional or nullable on creation in draft status).*
* **Response:** `201 Created` returning `CourseResponse` with `status: "draft"`.
* **Errors:**
  * `401 Unauthorized`: Token missing or expired.
  * `403 Forbidden`: `{"detail": "Instructor role required"}`
  * `422 Unprocessable Entity`: Title missing or blank (`{"detail": "..."}`)

#### 2. Public Catalog Listing (`GET /courses`)
* **Auth Required:** None
* **Request Body:** None
* **Response:** `200 OK` returning `List[CourseResponse]`. Returns only courses where `status = 'published'`.
* **Errors:** None (returns empty list `[]` if no published courses).

#### 3. Course Details (`GET /courses/{id}`)
* **Auth Required:** Optional
* **Request Body:** None
* **Response:** `200 OK` returning `CourseResponse`.
* **Errors:**
  * `403 Forbidden`: Course is in `draft` status and requesting user is unauthenticated, a learner, or not the course owner (`{"detail": "Course not found"}` / `{"detail": "You do not have permission to view this draft course"}`).
  * `404 Not Found`: `{"detail": "Course not found"}`

#### 4. Instructor Portfolio Listing (`GET /instructor/courses`)
* **Auth Required:** `Bearer JWT` (Role: `"instructor"`)
* **Request Body:** None
* **Response:** `200 OK` returning `List[CourseResponse]`. Returns all courses where `instructor_id == current_user.id` (both `draft` and `published`).
* **Errors:**
  * `401 Unauthorized`: Token missing or expired.
  * `403 Forbidden`: `{"detail": "Instructor role required"}`

#### 5. Update Course Metadata (`PUT /courses/{id}`)
* **Auth Required:** `Bearer JWT` (Role: `"instructor"` + Course Owner)
* **Request Body (`UpdateCourseRequest`):**
  ```json
  {
    "title": "Advanced FastAPI & React Architecture",
    "description": "Updated course content description."
  }
  ```
* **Response:** `200 OK` returning updated `CourseResponse`.
* **Errors:**
  * `401 Unauthorized`: Token missing or expired.
  * `403 Forbidden`: Not an instructor (`{"detail": "Instructor role required"}`) OR not course owner (`{"detail": "You do not have permission to modify this course"}`).
  * `404 Not Found`: `{"detail": "Course not found"}`
  * `422 Unprocessable Entity`: Invalid title payload.

#### 6. Publish Course (`POST /courses/{id}/publish`)
* **Auth Required:** `Bearer JWT` (Role: `"instructor"` + Course Owner)
* **Request Body:** None
* **Response:** `200 OK` returning updated `CourseResponse` with `status: "published"`.
* **Validation Guard:** Checks that `title` and `description` are non-null, non-empty, and non-whitespace.
* **Errors:**
  * `401 Unauthorized`: Token missing or expired.
  * `403 Forbidden`: Not course owner (`{"detail": "You do not have permission to modify this course"}`).
  * `404 Not Found`: `{"detail": "Course not found"}`
  * `422 Unprocessable Entity`: Missing required content:
    * `{"detail": "Cannot publish course without a title"}`
    * `{"detail": "Cannot publish course without a description"}`

#### 7. Unpublish / Revert to Draft (`POST /courses/{id}/unpublish`)
* **Auth Required:** `Bearer JWT` (Role: `"instructor"` + Course Owner)
* **Request Body:** None
* **Response:** `200 OK` returning updated `CourseResponse` with `status: "draft"`.
* **Behavior:** Idempotent (if already `draft`, returns `200 OK` with `status: "draft"`).
* **Errors:**
  * `401 Unauthorized`: Token missing or expired.
  * `403 Forbidden`: Not course owner (`{"detail": "You do not have permission to modify this course"}`).
  * `404 Not Found`: `{"detail": "Course not found"}`

#### 8. Delete Course (`DELETE /courses/{id}`)
* **Auth Required:** `Bearer JWT` (Role: `"instructor"` + Course Owner)
* **Request Body:** None
* **Response:** `204 No Content`
* **Errors:**
  * `401 Unauthorized`: Token missing or expired.
  * `403 Forbidden`: Not course owner (`{"detail": "You do not have permission to modify this course"}`).
  * `404 Not Found`: `{"detail": "Course not found"}`

---

## 2. Data Model

### 2.1 Entity Relationship Diagram

```
+------------------------------------+          +------------------------------------+
|               User                 |          |               Course               |
+------------------------------------+          +------------------------------------+
| id (PK, UUID)                      | 1      * | id (PK, UUID)                      |
| email (String)                     |<---------| title (String 255)                 |
| password_hash (String)             |          | description (Text, Nullable)       |
| roles (JSON Array: ["instructor"])|          | status (String 20: 'draft'|'pub') |
| created_at (DateTime)              |          | instructor_id (FK -> users.id)     |
+------------------------------------+          | created_at (DateTime)              |
                                                | updated_at (DateTime)              |
                                                +------------------------------------+
```

### 2.2 Course ORM Model Definition

The `Course` entity will be added to [`backend/app/models.py`](file:///home/demoaitools/demo/learnflow/backend/app/models.py).

```python
class Course(Base):
    __tablename__ = "courses"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="draft", nullable=False)
    instructor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )

    instructor: Mapped["User"] = relationship(back_populates="courses")
```

### 2.3 User Model Updates

The existing [`User`](file:///home/demoaitools/demo/learnflow/backend/app/models.py#L16-L29) model in [`backend/app/models.py`](file:///home/demoaitools/demo/learnflow/backend/app/models.py) is updated to include the reciprocal relationship:

```python
    courses: Mapped[list["Course"]] = relationship(
        back_populates="instructor", cascade="all, delete-orphan"
    )
```

* **Role Extension:** User roles are stored in `users.roles` as a JSON array (`Mapped[list]`). Default users have `["learner"]`. Instructors have `["learner", "instructor"]` or `["instructor"]`.
* **Cascade Delete:** Deleting an instructor user automatically cascade deletes all courses owned by that instructor via database foreign key `ON DELETE CASCADE`.

---

## 3. Authorization Design

Authorization is implemented centrally via FastAPI dependency injection in [`backend/app/deps.py`](file:///home/demoaitools/demo/learnflow/backend/app/deps.py), extending the existing [`get_current_user`](file:///home/demoaitools/demo/learnflow/backend/app/deps.py#L36-L58) dependency.

### 3.1 Dependency Specifications

#### 1. `require_instructor` Dependency
Validates that the authenticated user possesses the `"instructor"` role.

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

#### 2. `get_course_with_ownership` Dependency
Fetches a course by `id` parameter and enforces that the current user is the owning instructor.

```python
async def get_course_with_ownership(
    course_id: uuid.UUID,
    current_user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> Course:
    course = (await db.execute(select(Course).where(Course.id == course_id))).scalar_one_or_none()
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found",
        )
    if course.instructor_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this course",
        )
    return course
```

### 3.2 Rationale: Why Dependency Injection Over Inline Handler Checks

1. **Elimination of Boilerplate & DRY:**
   Inline checks require every route handler (`PUT`, `DELETE`, `POST /publish`, `POST /unpublish`) to repeat queries, `None` checks, and UUID comparison code. Using `Depends(get_course_with_ownership)` delivers the fully validated `Course` ORM object directly to the handler signature.

2. **Security by Design & Unbypassable Guard Rails:**
   If ownership checks are written inline inside handler functions, developer oversight can accidentally omit an authorization check on a new route. By encapsulating authorization in reusable FastAPI dependencies declared at the route signature level, execution of authorization logic is guaranteed before any handler execution or state change occurs.

3. **Separation of Concerns:**
   Route handlers remain pure business logic (invoking state transitions, updating metadata, or executing deletes). Authentication, role verification, and record ownership reside cleanly in the security layer ([`backend/app/deps.py`](file:///home/demoaitools/demo/learnflow/backend/app/deps.py)).

4. **Testability:**
   FastAPI allows dependencies to be overridden during testing (`app.dependency_overrides[get_course_with_ownership] = ...`), simplifying unit testing of handlers without complex database mocking.

---

## 4. Frontend Component Contract

### 4.1 Screen Contracts & Layouts

#### 1. Course List View (`CourseListView.tsx`)
* **Catalog Tab (Learner/Public):**
  * Displays public grid of published courses fetched via `coursesApi.listPublic()`.
  * Shows course title, description summary, and instructor name.
* **Portfolio Tab (Instructor):**
  * Displays instructor's courses fetched via `coursesApi.listMine()`.
  * Renders status badge (`Draft` in gray/amber, `Published` in green).
  * Action buttons per row:
    * **Edit Metadata** (Opens `CourseFormModal` in edit mode).
    * **Publish / Unpublish Toggle** (Triggers `PublishToggle` action).
    * **Delete** (Triggers deletion confirmation).
  * Primary header action: **"Create Course"** button.

#### 2. Course Form Modal (`CourseFormModal.tsx`)
* **Mode:** Dual-purpose for Create (`POST /courses`) and Edit (`PUT /courses/{id}`).
* **Form Controls:**
  * Title field using [`Input`](file:///home/demoaitools/demo/learnflow/frontend/src/ds/Input.tsx) (`label="Course Title"`, `required`).
  * Description field using styled textarea/input (`label="Description"`).
* **Actions:**
  * Save Button using [`Button`](file:///home/demoaitools/demo/learnflow/frontend/src/ds/Button.tsx) (`variant="primary"`, `loading` when submitting).
  * Cancel Button using [`Button`](file:///home/demoaitools/demo/learnflow/frontend/src/ds/Button.tsx) (`variant="secondary"`).
* **Error Handling:** Displays inline [`Alert`](file:///home/demoaitools/demo/learnflow/frontend/src/ds/Alert.tsx) (`tone="danger"`) on submission errors.

#### 3. Publish Toggle Component (`PublishToggle.tsx`)
* **Function:** Invokes `coursesApi.publish(id)` when in `draft` status, or `coursesApi.unpublish(id)` when in `published` status.
* **Validation Feedback:** If publishing fails with HTTP 422 (e.g. empty title or description), displays an inline [`Alert`](file:///home/demoaitools/demo/learnflow/frontend/src/ds/Alert.tsx) with `tone="danger"` stating the exact backend error message (e.g., `"Cannot publish course without a description"`).

---

### 4.2 Design System Component Reuse Table

All components strictly reuse the existing LearnFlow design system in `frontend/src/ds/`:

| Screen / Feature | DS Component | Path | Variant / Props | Purpose |
|------------------|--------------|------|-----------------|---------|
| Course List | [`Button`](file:///home/demoaitools/demo/learnflow/frontend/src/ds/Button.tsx) | `frontend/src/ds/Button.tsx` | `variant="primary"`, `size="md"` | "Create Course" header action |
| Course Row | [`Button`](file:///home/demoaitools/demo/learnflow/frontend/src/ds/Button.tsx) | `frontend/src/ds/Button.tsx` | `variant="secondary"`, `size="sm"` | "Edit Course" action |
| Course Row | [`Button`](file:///home/demoaitools/demo/learnflow/frontend/src/ds/Button.tsx) | `frontend/src/ds/Button.tsx` | `variant="danger"`, `size="sm"` | "Delete Course" action |
| Form Modal | [`Input`](file:///home/demoaitools/demo/learnflow/frontend/src/ds/Input.tsx) | `frontend/src/ds/Input.tsx` | `label="Course Title"`, `required` | Course title text field |
| Form / Actions | [`Alert`](file:///home/demoaitools/demo/learnflow/frontend/src/ds/Alert.tsx) | `frontend/src/ds/Alert.tsx` | `tone="danger"` / `tone="success"` | Displaying publishing validation errors & action status |
| Actions | [`icons.tsx`](file:///home/demoaitools/demo/learnflow/frontend/src/ds/icons.tsx) | `frontend/src/ds/icons.tsx` | SVG icons | Edit, Trash, Plus, Eye SVG icons |

---

### 4.3 `coursesApi` Client Module Specification (`frontend/src/api/courses.ts`)

Following the design established in [`frontend/src/api/auth.ts`](file:///home/demoaitools/demo/learnflow/frontend/src/api/auth.ts), the `coursesApi` module exports typed interfaces and client methods using the common `request<T>` helper or fetch wrapper.

```typescript
export type CourseStatus = 'draft' | 'published';

export interface Course {
  id: string;
  title: string;
  description: string | null;
  status: CourseStatus;
  instructor_id: string;
  created_at: string;
  updated_at: string;
}

export interface CreateCoursePayload {
  title: string;
  description?: string | null;
}

export interface UpdateCoursePayload {
  title: string;
  description?: string | null;
}

export const coursesApi = {
  /** Fetch all published courses for public catalog. */
  listPublic: (): Promise<Course[]> =>
    request<Course[]>('/courses', undefined, 'GET'),

  /** Fetch a specific course by ID. */
  getById: (id: string): Promise<Course> =>
    request<Course>(`/courses/${id}`, undefined, 'GET'),

  /** Fetch all courses owned by current instructor (drafts & published). */
  listMine: (): Promise<Course[]> =>
    request<Course[]>('/instructor/courses', undefined, 'GET'),

  /** Create a new course in draft status. */
  create: (payload: CreateCoursePayload): Promise<Course> =>
    request<Course>('/courses', payload, 'POST'),

  /** Update course title and description. */
  update: (id: string, payload: UpdateCoursePayload): Promise<Course> =>
    request<Course>(`/courses/${id}`, payload, 'PUT'),

  /** Transition course from draft to published. */
  publish: (id: string): Promise<Course> =>
    request<Course>(`/courses/${id}/publish`, undefined, 'POST'),

  /** Transition course from published to draft. */
  unpublish: (id: string): Promise<Course> =>
    request<Course>(`/courses/${id}/unpublish`, undefined, 'POST'),

  /** Delete a course owned by current instructor. */
  delete: (id: string): Promise<void> =>
    request<void>(`/courses/${id}`, undefined, 'DELETE'),
};
```

---

## 5. Non-Scope & Visual Design Note

> [!NOTE]
> **Visual Design & Presentation Artifacts Out of Scope:**  
> Visual design tasks—including Gamma presentation decks, v0 screen generation, and Figma layout creation—do not have an Antigravity SDK automation route and remain manual, browser-based tasks for the design team. Implementation proceeds directly from this technical design specification and existing design system components in `frontend/src/ds/`.
