# LearnFlow — UC-2 Technical Design Specification

**Feature Area:** Course Creation & Management, Draft/Publish State Machine, Role-Based Access Control, Course Ownership  
**Stack Context:** FastAPI · SQLAlchemy · React 19 · TypeScript · Tailwind  
**Document Type:** Technical Design Specification  
**Status:** Approved v1.0  
**Date:** 2026-08-29  

---

## 1. API Contract

The Course Creation & Management API provides endpoints for public catalog browsing, instructor portfolio management, course CRUD operations, and draft/published state transitions. All instructor management endpoints require Bearer token authentication and the `instructor` role. Resource ownership controls are strictly enforced on all course mutation and deletion operations.

### 1.1 Endpoint Overview Matrix

| Method | Path | Auth Required | Request Body | Response (Success) | Error Codes & Details |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `POST` | `/courses` | `require_instructor` | `CreateCoursePayload` | `201 Created`<br>`CourseResponse` | `401 Unauthorized`<br>`403 Forbidden` (`{"detail": "Instructor role required"}`)<br>`422 Unprocessable Entity` |
| `GET` | `/courses` | Public (None) | None | `200 OK`<br>`List[CourseResponse]` | N/A |
| `GET` | `/courses/mine` | `require_instructor` | None | `200 OK`<br>`List[CourseResponse]` | `401 Unauthorized`<br>`403 Forbidden` (`{"detail": "Instructor role required"}`) |
| `GET` | `/courses/{id}` | Optional / Conditional | None | `200 OK`<br>`CourseResponse` | `401 Unauthorized` (if draft & unauthenticated)<br>`403 Forbidden` (`{"detail": "You do not have permission to view this draft course"}`)<br>`404 Not Found` |
| `PUT` | `/courses/{id}` | `require_instructor` + Owner | `UpdateCoursePayload` | `200 OK`<br>`CourseResponse` | `401 Unauthorized`<br>`403 Forbidden` (`"Instructor role required"` / `"You do not have permission to modify this course"`) <br>`404 Not Found`<br>`422 Unprocessable Entity` |
| `POST` | `/courses/{id}/publish` | `require_instructor` + Owner | None (`{}`) | `200 OK`<br>`CourseResponse` | `401 Unauthorized`<br>`403 Forbidden` (`"Instructor role required"` / `"You do not have permission to modify this course"`) <br>`404 Not Found`<br>`422 Unprocessable Entity` (`"Cannot publish a course without a title"` / `"Cannot publish a course without a description"`) |
| `POST` | `/courses/{id}/unpublish` | `require_instructor` + Owner | None (`{}`) | `200 OK`<br>`CourseResponse` | `401 Unauthorized`<br>`403 Forbidden` (`"Instructor role required"` / `"You do not have permission to modify this course"`) <br>`404 Not Found` |
| `DELETE` | `/courses/{id}` | `require_instructor` + Owner | None | `204 No Content` | `401 Unauthorized`<br>`403 Forbidden` (`"Instructor role required"` / `"You do not have permission to modify this course"`) <br>`404 Not Found` |

---

### 1.2 Payload Schemas & Specifications

#### 1.2.1 `CreateCoursePayload` (Pydantic Schema)
```python
class CreateCoursePayload(BaseModel):
    title: str = Field(..., min_length=1, max_length=255, description="Title of the course")
    description: str = Field(..., min_length=1, description="Detailed description of the course")
```

#### 1.2.2 `UpdateCoursePayload` (Pydantic Schema)
```python
class UpdateCoursePayload(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = Field(None, min_length=1)
```

#### 1.2.3 `CourseResponse` (Pydantic Schema)
```python
class CourseResponse(BaseModel):
    id: uuid.UUID
    title: str
    description: str
    status: Literal["draft", "published"]
    instructor_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
```

---

### 1.3 Detailed Endpoint Behavior

1. **`POST /courses`**
   - **Behavior:** Creates a new course record where `instructor_id` is set to `current_user.id`.
   - **Default State:** Always forces initial `status = "draft"`, regardless of any state value passed in request payloads.
   - **Errors:** Returns `403 Forbidden` with `{"detail": "Instructor role required"}` if caller lacks the `"instructor"` role string in `current_user.roles`.

2. **`GET /courses`**
   - **Behavior:** Public catalog listing. Returns `CourseResponse[]` containing ONLY courses with `status == "published"`.
   - **Filtering:** All `draft` status courses are excluded at SQL query level (`where(Course.status == "published")`). Accessible without authentication.

3. **`GET /courses/mine`**
   - **Behavior:** Personal portfolio listing for instructors. Returns `CourseResponse[]` containing all courses where `instructor_id == current_user.id`.
   - **Content:** Includes both `draft` and `published` courses owned by the calling instructor.
   - **Errors:** Returns `403 Forbidden` with `{"detail": "Instructor role required"}` if caller is a learner.

4. **`GET /courses/{id}`**
   - **Behavior:** Fetches single course detail.
   - **Access Rules:**
     - If course `status == "published"`: Returns `200 OK` with `CourseResponse` to any caller.
     - If course `status == "draft"`: Accessible ONLY if caller is authenticated AND `current_user.id == course.instructor_id`.
   - **Errors:** Returns `403 Forbidden` with `{"detail": "You do not have permission to view this draft course"}` (or `404 Not Found`) if non-owner attempts to inspect draft details.

5. **`PUT /courses/{id}`**
   - **Behavior:** Updates `title` and/or `description` of an existing course. Automatically updates `updated_at` to current UTC timestamp.
   - **Errors:** Returns `403 Forbidden` with `{"detail": "You do not have permission to modify this course"}` if `course.instructor_id != current_user.id`.

6. **`POST /courses/{id}/publish`**
   - **Behavior:** Transitions course `status` from `"draft"` to `"published"`. Idempotent (returns `200 OK` if course is already published).
   - **Pre-Publish Completeness Validation:** Validates that `title` and `description` are non-null and non-whitespace strings after trimming.
   - **Errors:**
     - Empty/whitespace `title`: HTTP 422 Unprocessable Entity with `{"detail": "Cannot publish a course without a title"}`. Course status remains `"draft"`.
     - Empty/whitespace `description`: HTTP 422 Unprocessable Entity with `{"detail": "Cannot publish a course without a description"}`. Course status remains `"draft"`.
     - Non-owner attempt: HTTP 403 Forbidden with `{"detail": "You do not have permission to modify this course"}`.

7. **`POST /courses/{id}/unpublish`**
   - **Behavior:** Transitions course `status` from `"published"` back to `"draft"`. Idempotent. Instantly excludes course from public `GET /courses` catalog listing.
   - **Errors:** Returns HTTP 403 Forbidden with `{"detail": "You do not have permission to modify this course"}` if caller is not the owner.

8. **`DELETE /courses/{id}`**
   - **Behavior:** Permanently deletes course record from PostgreSQL.
   - **Response:** HTTP `204 No Content`.
   - **Errors:** Returns HTTP 403 Forbidden with `{"detail": "You do not have permission to modify this course"}` if caller is not the owner.

---

## 2. Data Model

### 2.1 SQLAlchemy Model Definition (`backend/app/models.py`)

The `Course` entity models educational courses owned by instructors:

```python
class Course(Base):
    __tablename__ = "courses"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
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

### 2.2 Relationship on `User` Model (`backend/app/models.py`)

To establish bidirectional navigation, `User` is updated with a `courses` relationship:

```python
class User(Base):
    # ... existing fields ...
    courses: Mapped[list["Course"]] = relationship(
        back_populates="instructor", cascade="all, delete-orphan"
    )
```

### 2.3 Field Specifications & Constraints

| Field Name | Type | Key / Constraint | Description |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | Primary Key, `uuid4()` | Unique course identifier |
| `title` | `String(255)` | Non-nullable | Title of course |
| `description` | `Text` | Non-nullable | Detailed course description |
| `status` | `String(20)` | Default `"draft"`, Indexed | Enum state: `"draft"` or `"published"` |
| `instructor_id` | `UUID` | FK -> `users.id` (`ON DELETE CASCADE`), Indexed | Course owner reference |
| `created_at` | `DateTime` | Default `utcnow()` | Creation timestamp (UTC) |
| `updated_at` | `DateTime` | Default `utcnow()`, On update `utcnow()` | Modification timestamp (UTC) |

### 2.4 Database Migration Guidelines
Alembic migrations must execute inside the project virtual environment:
```bash
backend/.venv/bin/python -m alembic revision --autogenerate -m "create courses table"
backend/.venv/bin/python -m alembic upgrade head
```

---

## 3. Authorization Design

### 3.1 Defense-in-Depth Architecture

Authorization in UC-2 enforces a multi-tiered security pipeline:

1. **Authentication Layer (`get_current_user` in `backend/app/deps.py`):** Decodes JWT access token, verifies expiration, checks user existence in `users` table, and returns `UserContext(id, email, roles)`.
2. **Role-Based Access Control (RBAC) Layer (`require_instructor` in `backend/app/deps.py`):** Validates that `"instructor"` is present in `current_user.roles`.
3. **Resource Ownership Layer (`get_owned_course` / `verify_course_ownership`):** Queries database for target `Course` and verifies `course.instructor_id == current_user.id`.

```
  Request -> [get_current_user] -> [require_instructor] -> [get_owned_course] -> Route Handler
               (401 Auth)           (403 Role Check)        (403/404 Ownership)
```

### 3.2 Centralized `require_instructor` Dependency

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

#### Architectural Rationale for Dependency Enforcement:
- **Centralized Guard:** Placing role checks in FastAPI route dependencies (`Depends(require_instructor)`) ensures authorization runs BEFORE route handlers unpack payloads or execute business logic.
- **Elimination of Duplication:** Prevents repetitive inline `if "instructor" not in user.roles:` blocks in every route function, reducing risk of developer omission.
- **Declarative Route Signature:** Explicitly documents RBAC requirements in FastAPI route signatures and OpenAPI specs.
- **Testing Efficiency:** Facilitates overriding authorization context in unit/integration test suites via FastAPI `app.dependency_overrides`.

### 3.3 Ownership Enforcement Strategy

Ownership checks require fetching the specific `Course` record from PostgreSQL:

```python
async def get_owned_course(
    course_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: UserContext = Depends(require_instructor),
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

---

## 4. Frontend Component Contract

### 4.1 Required Screens & Component Architecture

The frontend implementation utilizes three core UI views built with LearnFlow Design System primitives (`frontend/src/ds/`).

#### 4.1.1 Instructor Dashboard / Course List (`CourseListPage`)
- **Purpose:** Renders the public catalog or instructor personal portfolio (`/courses/mine`).
- **Features:** Grid/List of course cards showing title, description snippet, status badge (`Draft` or `Published`), creation timestamp, and action buttons.
- **Design System Reuse:**
  - `Button`: "Create Course" (primary), "Edit" (secondary), "Delete" (danger with confirmation), "Publish / Unpublish" toggle.
  - `Alert`: Displays error notifications (e.g. deletion failure or permission errors).
  - `Input`: Search filter input for filtering course titles.
  - `icons.tsx`: Status badges and action icons (Edit pencil, Trash bin, Lock icon).

#### 4.1.2 Course Creation & Modification Modal/Form (`CourseForm`)
- **Purpose:** Form for initializing or editing course metadata.
- **Form Controls:**
  - `title`: Single-line text input.
  - `description`: Multi-line text area styled using LearnFlow CSS variable tokens (`var(--field-bg)`, `var(--field-border)`, `var(--radius-md)`).
- **Validation Handling:** Client-side pre-submit empty check; displays server-side HTTP 422 validation error messages.
- **Design System Reuse:**
  - `Input`: Title field with label, required asterisk (`*`), and error helper text.
  - `Button`: "Save as Draft" (primary/secondary with `loading` spinner prop), "Cancel" (ghost).
  - `Alert`: Form-level error banner for server failure messages.

#### 4.1.3 Publish / Unpublish Control Component (`PublishToggle`)
- **Purpose:** Manages the state transition between `draft` and `published`.
- **Behavior & Workflow:**
  - Displays current state badge (`Draft` in warning/amber vs `Published` in success/green).
  - In `draft` state: Clicking "Publish Course" issues `POST /courses/{id}/publish`. If API returns HTTP 422 (missing title or description), renders an inline `Alert` (tone="danger") displaying `"Cannot publish a course without a title"` or `"Cannot publish a course without a description"`.
  - In `published` state: Clicking "Unpublish" issues `POST /courses/{id}/unpublish`, reverting course status to `draft`.
- **Design System Reuse:**
  - `Button`: Async action buttons with loading spinner.
  - `Alert`: Validation failure error banners (tone="danger").

---

### 4.2 Frontend Client Module (`frontend/src/api/courses.ts`)

The API client module standardizes authentication headers using `getAccessToken()` from `auth.ts` and maps errors to `ApiError`.

```typescript
import { getAccessToken, ApiError } from './auth';

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000').replace(/\/+$/, '');

export interface Course {
  id: string;
  title: string;
  description: string;
  status: 'draft' | 'published';
  instructor_id: string;
  created_at: string;
  updated_at: string;
}

export interface CreateCoursePayload {
  title: string;
  description: string;
}

export interface UpdateCoursePayload {
  title?: string;
  description?: string;
}

async function request<T>(path: string, body?: unknown, method = 'GET'): Promise<T> {
  const token = getAccessToken();
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method,
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      credentials: 'include',
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, 'Could not reach the server. Is the API running on :8000?');
  }

  const data = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) {
    const detail = data?.detail;
    if (typeof detail === 'string') {
      throw new ApiError(res.status, detail);
    }
    throw new ApiError(res.status, 'An unexpected error occurred.');
  }
  return data as T;
}

export const coursesApi = {
  listPublic: () => request<Course[]>('/courses', undefined, 'GET'),

  listMine: () => request<Course[]>('/courses/mine', undefined, 'GET'),

  getById: (id: string) => request<Course>(`/courses/${id}`, undefined, 'GET'),

  create: (payload: CreateCoursePayload) => request<Course>('/courses', payload, 'POST'),

  update: (id: string, payload: UpdateCoursePayload) => request<Course>(`/courses/${id}`, payload, 'PUT'),

  publish: (id: string) => request<Course>(`/courses/${id}/publish`, {}, 'POST'),

  unpublish: (id: string) => request<Course>(`/courses/${id}/unpublish`, {}, 'POST'),

  delete: (id: string) => request<void>(`/courses/${id}`, undefined, 'DELETE'),
};
```

---

## 5. Visual Design Scope Note

> [!NOTE]
> Visual design tasks — including Gamma deck generation, v0 screen iteration, and Figma layout creation — do not possess an Antigravity SDK automation path and remain manual browser tasks. Implementation will proceed directly from the technical component contracts and LearnFlow Design System tokens defined in this specification.
