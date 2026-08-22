# LearnFlow — UC-2: Course Creation & Management Design Specification

**Document Type:** Technical Design Document & Architecture Specification  
**Feature Area:** Course Creation, Editing, Publishing State Machine, Listing, Deletion, & Role-Based Access Control (UC-2)  
**Target Audience:** Backend Developers, Frontend Developers, UI Designers  
**Status:** Approved Specification  
**Date:** 2026-08-22  

---

## 1. API Contract

The UC-2 Course Creation & Management API provides endpoints for course lifecycle management, publishing state transitions, and catalog browsing. All endpoints adhere to REST conventions, returning standard JSON payloads and status codes.

### 1.1 Endpoint Overview Matrix

| Method | Path | Auth Required | Request Body | Response (Success) | Error Status Codes & Messages |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `POST` | `/courses` | `Bearer` (Instructor) | `CourseCreate` | `201 Created`<br>`CourseResponse` | `401` Unauthorized<br>`403` `{"detail": "Instructor role required"}`<br>`422` Validation Error (missing/blank title) |
| `GET` | `/courses` | None (Public) | None | `200 OK`<br>`list[CourseResponse]` | None (`200` with empty array if no published courses) |
| `GET` | `/courses/my-courses` | `Bearer` (Instructor) | None | `200 OK`<br>`list[CourseResponse]` | `401` Unauthorized<br>`403` `{"detail": "Instructor role required"}` |
| `GET` | `/courses/{id}` | Public (Published) / `Bearer` (Draft Owner) | None | `200 OK`<br>`CourseResponse` | `401` Unauthorized<br>`403` `{"detail": "You do not have permission to view this draft course"}`<br>`404` `{"detail": "Course not found"}`<br>`422` Invalid UUID format |
| `PATCH` | `/courses/{id}` | `Bearer` (Instructor Owner) | `CourseUpdate` | `200 OK`<br>`CourseResponse` | `401` Unauthorized<br>`403` `{"detail": "Instructor role required"}` or `{"detail": "You do not have permission to modify this course"}`<br>`404` `{"detail": "Course not found"}`<br>`422` Validation Error |
| `POST` | `/courses/{id}/publish` | `Bearer` (Instructor Owner) | None | `200 OK`<br>`CourseResponse` | `400` `{"detail": "Cannot publish course without a title"}` or `{"detail": "Cannot publish course without a description"}`<br>`401` Unauthorized<br>`403` `{"detail": "Instructor role required"}` or `{"detail": "You do not have permission to modify this course"}`<br>`404` `{"detail": "Course not found"}` |
| `POST` | `/courses/{id}/unpublish` | `Bearer` (Instructor Owner) | None | `200 OK`<br>`CourseResponse` | `401` Unauthorized<br>`403` `{"detail": "Instructor role required"}` or `{"detail": "You do not have permission to modify this course"}`<br>`404` `{"detail": "Course not found"}` |
| `DELETE` | `/courses/{id}` | `Bearer` (Instructor Owner) | None | `204 No Content` | `401` Unauthorized<br>`403` `{"detail": "Instructor role required"}` or `{"detail": "You do not have permission to modify this course"}`<br>`404` `{"detail": "Course not found"}` |

### 1.2 Data Transfer Objects (DTO Schemas)

#### `CourseCreate` (Request)
```json
{
  "title": "Introduction to Python Programming",
  "description": "Learn basic Python syntax, data structures, and control flow."
}
```
* **Validation**: `title` is required (1..255 chars, automatically stripped of leading/trailing whitespace; cannot be blank). `description` is optional at creation time.

#### `CourseUpdate` (Request)
```json
{
  "title": "Advanced Python Programming",
  "description": "Master async/await, decorators, and meta-programming."
}
```
* **Validation**: All fields optional; missing/omitted fields remain unchanged.

#### `CourseResponse` (Response)
```json
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "title": "Introduction to Python Programming",
  "description": "Learn basic Python syntax, data structures, and control flow.",
  "status": "draft",
  "instructor_id": "c9bf9e57-1685-4c89-bafb-ff5af830be8a",
  "created_at": "2026-08-22T18:00:00Z",
  "updated_at": "2026-08-22T18:00:00Z"
}
```

---

## 2. Data Model

The Course model represents an educational offering created by an instructor. It maintains a foreign key reference to the `users` table and manages state transitions between `draft` and `published`.

### 2.1 Entity Relationship Diagram

```
+---------------------------------------+         +---------------------------------------+
|                 users                 |         |                courses                |
+---------------------------------------+         +---------------------------------------+
| id            : Uuid (PK)             | <-----+ | id            : Uuid (PK)             |
| email         : String(320) (Unique)  |       | | title         : String(255)           |
| password_hash : String(255)           |       | | description   : Text (Nullable)       |
| email_verified: Boolean               |       | | status        : String(20)            |
| roles         : JSON                  |       | | instructor_id : Uuid (FK -> users.id)|
| created_at    : DateTime              |       | | created_at    : DateTime              |
+---------------------------------------+         | updated_at    : DateTime              |
                                                  +---------------------------------------+
```

### 2.2 SQLAlchemy Table Specification

The `Course` ORM class will be defined in [`backend/app/models.py`](file:///home/demoaitools/demo/learnflow/backend/app/models.py):

```python
class Course(Base):
    __tablename__ = "courses"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="draft", nullable=False, index=True)
    instructor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )

    instructor: Mapped["User"] = relationship(back_populates="courses")
```

The `User` ORM class in [`backend/app/models.py`](file:///home/demoaitools/demo/learnflow/backend/app/models.py) will be updated with:

```python
    courses: Mapped[list["Course"]] = relationship(
        back_populates="instructor", cascade="all, delete-orphan"
    )
```

### 2.3 Status Enum & Database Indexing
- **Status Values**: Restrict status to `'draft'` (default) or `'published'`.
- **Indexing**: B-tree indexes placed on `courses.status` and `courses.instructor_id` for optimized querying of the public catalog (`GET /courses`) and instructor portfolio (`GET /courses/my-courses`).
- **Database Migration**: Executed via the project virtual environment command:
  `backend/.venv/bin/python -m alembic revision --autogenerate -m "add_course_model"`

---

## 3. Authorization Design

Authorization in UC-2 enforces two strict authorization boundaries:
1. **Role Enforcement**: Ensuring the request originates from a user with the `instructor` role.
2. **Ownership Enforcement**: Ensuring that only the instructor who created a course (`course.instructor_id == current_user.id`) can view its draft, edit, publish, unpublish, or delete it.

### 3.1 Encapsulation in Custom Dependencies

Rather than writing inline role checks or DB lookup / ownership logic in individual endpoint handlers, access control is implemented via modular FastAPI dependencies in [`backend/app/deps.py`](file:///home/demoaitools/demo/learnflow/backend/app/deps.py).

#### 1. Role Guard Dependency (`require_instructor`)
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

#### 2. Ownership Guard Dependency (`require_course_owner`)
```python
async def require_course_owner(
    id: uuid.UUID,
    current_user: UserContext = Depends(require_instructor),
    db: AsyncSession = Depends(get_db),
) -> Course:
    course = (await db.execute(select(Course).where(Course.id == id))).scalar_one_or_none()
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

### 3.2 Rationale & Architectural Advantages

1. **DRY & Preventative Security**: Replaces redundant database retrieval, 404 validation, and ownership check code across `PATCH /courses/{id}`, `POST /courses/{id}/publish`, `POST /courses/{id}/unpublish`, and `DELETE /courses/{id}`.
2. **Separation of Concerns**: Handler functions receive an authenticated `UserContext` and pre-validated `Course` ORM instance, allowing handlers to focus purely on business logic and state transitions.
3. **Defense-in-Depth**: Eliminates the risk of a developer forgetting to add an inline authorization check when adding or refactoring endpoints.
4. **Testability**: Dependencies can be independently tested and overridden during unit/integration tests using FastAPI's `app.dependency_overrides`.

---

## 4. Frontend Component Contract

The frontend specification defines the required UI screens, component reusability from `frontend/src/ds/`, and the shape of the `coursesApi` client module.

### 4.1 Screen Breakdown & Functionality

#### Screen 1: Course List Screen (`MyCoursesPage` & `PublicCatalogPage`)
- **My Courses View (`/instructor/courses`)**:
  - Lists all courses owned by the authenticated instructor (both `draft` and `published`).
  - Provides a primary "Create Course" action button opening the Course Form modal/page.
  - Renders course cards displaying title, description excerpt, status pill (`Draft` vs `Published`), and action buttons (Edit, Publish/Unpublish toggle, Delete).
- **Public Catalog View (`/courses`)**:
  - Lists all published courses across all instructors. Accessible to all users (anonymous visitors, learners, instructors).

#### Screen 2: Course Form (`CourseForm` Modal / View)
- Form interface for creating a new course or editing an existing course (`title`, `description`).
- Validates that `title` is not empty. Displays field-level validation errors using `Input` props.
- Displays form-level error alerts using the `Alert` component.

#### Screen 3: Publish Toggle Component (`PublishToggle`)
- Displays current status badge (`Draft` [amber] vs `Published` [brand/emerald]).
- Action button toggling status between draft and published.
- Pre-publish client check: If title or description is empty or whitespace-only, displays an inline `Alert` (`tone="danger"`) before initiating the API request.

### 4.2 Design System Component Reuse (`frontend/src/ds/`)

The UC-2 screens reuse existing components from [`frontend/src/ds/`](file:///home/demoaitools/demo/learnflow/frontend/src/ds):

| Component | File Path | Usage in UC-2 |
| :--- | :--- | :--- |
| `Button` | [`Button.tsx`](file:///home/demoaitools/demo/learnflow/frontend/src/ds/Button.tsx) | Used for primary actions (Create Course, Save, Publish with `variant="primary"`), secondary actions (Edit, Unpublish with `variant="secondary"`), and dangerous actions (Delete with `variant="danger"`). Integrates `loading` state during async operations. |
| `Input` | [`Input.tsx`](file:///home/demoaitools/demo/learnflow/frontend/src/ds/Input.tsx) | Used for course title entry on `CourseForm`, supplying `label`, `error`, and `helper` props for inline validation feedback. |
| `Alert` | [`Alert.tsx`](file:///home/demoaitools/demo/learnflow/frontend/src/ds/Alert.tsx) | Displays top-level API error messages, permission denied notices (`tone="danger"`), and pre-publish requirement warnings (`tone="warning"`). |
| Glyphs | [`icons.tsx`](file:///home/demoaitools/demo/learnflow/frontend/src/ds/icons.tsx) | Action icon rendering matching the Lucide-style SVG pattern (1.5-2px stroke, no fill). |

### 4.3 Client API Module Shape (`frontend/src/api/courses.ts`)

The `coursesApi` module mirrors the established pattern in [`frontend/src/api/auth.ts`](file:///home/demoaitools/demo/learnflow/frontend/src/api/auth.ts), utilizing in-memory JWT bearer authentication, `credentials: 'include'`, and standardized `ApiError` mapping.

```typescript
export interface Course {
  id: string;
  title: string;
  description: string | null;
  status: 'draft' | 'published';
  instructor_id: string;
  created_at: string;
  updated_at: string;
}

export interface CreateCoursePayload {
  title: string;
  description?: string;
}

export interface UpdateCoursePayload {
  title?: string;
  description?: string;
}

export const coursesApi = {
  /** Fetch public course catalog (published courses only). */
  getCatalog: (): Promise<Course[]> =>
    request<Course[]>('/courses', undefined, 'GET'),

  /** Fetch instructor's owned courses (both draft and published). */
  getMyCourses: (): Promise<Course[]> =>
    request<Course[]>('/courses/my-courses', undefined, 'GET'),

  /** Fetch single course details by ID. */
  getCourse: (id: string): Promise<Course> =>
    request<Course>(`/courses/${id}`, undefined, 'GET'),

  /** Create a new course in draft status. */
  createCourse: (payload: CreateCoursePayload): Promise<Course> =>
    request<Course>('/courses', payload, 'POST'),

  /** Edit course title and/or description. */
  updateCourse: (id: string, payload: UpdateCoursePayload): Promise<Course> =>
    request<Course>(`/courses/${id}`, payload, 'PATCH'),

  /** Transition course from draft to published status. */
  publishCourse: (id: string): Promise<Course> =>
    request<Course>(`/courses/${id}/publish`, {}, 'POST'),

  /** Transition course from published to draft status. */
  unpublishCourse: (id: string): Promise<Course> =>
    request<Course>(`/courses/${id}/unpublish`, {}, 'POST'),

  /** Delete a course. */
  deleteCourse: (id: string): Promise<void> =>
    request<void>(`/courses/${id}`, undefined, 'DELETE'),
};
```

---

## 5. Visual Design Scope & Out-of-Scope Note

> [!NOTE]
> **Not Covered Here:** Visual design tasks (such as Gamma presentation decks, v0 screen generation, Figma canvas layout, or CSS styling prototypes) have no programmatic Antigravity SDK automation path and remain manual browser tasks. This specification serves as the complete, actionable technical contract for subsequent developer implementation and frontend component construction.
