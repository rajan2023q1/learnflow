"""UC-2 (Course Creation & Management) mapped onto the nine AI-SDLC phases,
one Antigravity SDK agent per phase.

Read this file top to bottom and you have the whole session: the nine phases the
course teaches, which of them an SDK agent can actually drive, and — the part
worth pausing on — *how narrow each agent's tool set is*. The requirements agent
cannot run a shell command. The review agent cannot edit a file. That is not
decoration; it is the safety model.

Phase 2 (Design) is deliberately partial and phase 9 (Monitoring) is deliberately
absent. See COVERAGE at the bottom.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from google.antigravity import BuiltinTools as T
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Tool sets — least privilege, per phase
# ---------------------------------------------------------------------------

# Look, but do not touch. No RUN_COMMAND: this agent cannot execute anything.
READ_ONLY = [T.VIEW_FILE, T.LIST_DIR, T.SEARCH_DIR, T.FIND_FILE]

# Read + author new documents. Still no shell.
AUTHOR = READ_ONLY + [T.CREATE_FILE]

# Read + write code + run commands. The only phases that get this are the ones
# that genuinely need it.
FULL = READ_ONLY + [T.CREATE_FILE, T.EDIT_FILE, T.RUN_COMMAND]

# Read + run (to get `git diff`, pytest output, a scanner) but NOT edit.
INSPECT = READ_ONLY + [T.RUN_COMMAND, T.CREATE_FILE]


# ---------------------------------------------------------------------------
# Structured output for the review phase
# ---------------------------------------------------------------------------


class Finding(BaseModel):
    """One code-review finding."""

    file: str = Field(description="Repo-relative path")
    line: int = Field(description="1-indexed line, or 0 if not line-specific")
    severity: str = Field(description="one of: blocker, major, minor, nit")
    category: str = Field(description="e.g. authorization, correctness, style")
    summary: str = Field(description="One sentence stating the defect")
    suggestion: str = Field(description="What to change")


class Review(BaseModel):
    """The review agent's structured verdict."""

    findings: list[Finding]
    verdict: str = Field(description="one of: approve, request-changes")


# ---------------------------------------------------------------------------
# Phase definition
# ---------------------------------------------------------------------------


@dataclass
class Phase:
    key: str  # --from / --only selector
    sdlc: int  # which of the nine course phases (1-9)
    title: str  # display name
    tools: list  # BuiltinTools this agent may call
    prompt: str  # the task
    instructions: str = ""  # phase-specific system instructions
    artifacts: list[str] = field(default_factory=list)  # repo-relative, checked after
    verify: str | None = None  # shell command that must exit 0
    schema: type[BaseModel] | None = None  # structured output, if any


# Prepended to every phase. AGENTS.md is appended at runtime by pipeline.py so
# the SDK agents obey exactly the same project rules the CLI does.
BASE_INSTRUCTIONS = """\
You are one stage of an automated SDLC pipeline building UC-2 (Course Creation &
Management) for LearnFlow, an LMS whose UC-1 authentication is already shipped.

Work only inside the repository workspace. Be surgical: change what the task asks
for and nothing else. Do not reformat files you did not otherwise change.

When you are finished, state in one line what you produced.
"""


PHASES: list[Phase] = [
    # -- 1 -----------------------------------------------------------------
    Phase(
        key="requirements",
        sdlc=1,
        title="Requirements",
        tools=AUTHOR,
        instructions=(
            "You are a business analyst. You write specifications, not code. "
            "You have no shell access by design."
        ),
        prompt="""\
Read docs/UC-1-requirements.md to learn the house format, then write
docs/UC-2-requirements.md for Course Creation & Management.

Cover:
- User stories for an instructor creating, editing, listing and deleting a course.
- Given/When/Then acceptance criteria for each.
- The publish/draft state machine: a course starts as draft, can be published,
  can be returned to draft. Publishing a course with no title or no description
  must fail.
- Ownership: only the instructor who owns a course may modify it. Anyone may read
  a published course. A non-owner attempting modification gets 403.
- The instructor role: today every user registers as "learner" only. State that
  UC-2 introduces the "instructor" role and that instructor-only endpoints must
  return 403 for a learner.
- A field table for the Course entity (UUID id, title, description, status,
  instructor_id, created_at, updated_at).

Match the numbering and heading style of UC-1-requirements.md.""",
        artifacts=["docs/UC-2-requirements.md"],
    ),
    # -- 2 -----------------------------------------------------------------
    Phase(
        key="design",
        sdlc=2,
        title="Design (partial — see COVERAGE)",
        tools=AUTHOR,
        instructions=(
            "You are a solution designer. You produce written specifications that a "
            "developer and a UI tool can both work from. You do not write code."
        ),
        prompt="""\
Read docs/UC-2-requirements.md, backend/app/models.py, backend/app/deps.py and
frontend/src/api/auth.ts. Then write docs/UC-2-design.md containing:

1. API contract — a table of endpoints (method, path, auth required, request body,
   response, error codes) for course CRUD and publish/unpublish.
2. Data model — the Course table and its relationship to users.
3. Authorization design — where the ownership check lives and why it belongs in a
   `require_instructor` dependency rather than inline in each handler.
4. Frontend component contract — the screens needed (course list, course form,
   publish toggle), which existing `frontend/src/ds/` components each reuses, and
   the shape of the `coursesApi` client module.
5. A short "not covered here" note: visual design (Gamma decks, v0 screen
   generation, Figma layout) has no Antigravity SDK path and stays a browser task.

Be concrete enough that the development phase can implement from this alone.""",
        artifacts=["docs/UC-2-design.md"],
    ),
    # -- 3 -----------------------------------------------------------------
    Phase(
        key="development",
        sdlc=3,
        title="Development",
        tools=FULL,
        instructions=(
            "You are a senior FastAPI engineer. Follow the project rules exactly — "
            "especially the flat module layout, async SQLAlchemy 2.0 style, and the "
            "instruction to reuse UC-1 auth rather than reinvent it."
        ),
        prompt="""\
Implement UC-2 from docs/UC-2-requirements.md and docs/UC-2-design.md.

Backend:
1. Add a `Course` model to backend/app/models.py (do NOT create a models package).
   UUID pk, title, description, status ("draft"/"published"), instructor_id FK to
   users.id, created_at/updated_at using `utcnow`.
2. Add Course schemas to backend/app/schemas.py.
3. Add a `require_instructor` dependency to backend/app/deps.py, built on the
   existing `get_current_user`. Remember `get_current_user` returns a
   `UserContext` dataclass with only id/email/roles — not an ORM row. It must
   raise 403 when "instructor" is not in user.roles.
4. Create backend/app/routers/courses.py with async CRUD plus publish/unpublish.
   Ownership check is `course.instructor_id != user.id` -> 403. Publishing a
   course with an empty title or description -> 422. Register the router in
   backend/app/main.py.
5. Generate the Alembic migration from inside backend/ using the venv:
   `cd backend && .venv/bin/python -m alembic revision --autogenerate -m "add course model"`
   then OPEN the generated file under backend/migrations/versions/ and confirm it
   contains a real `op.create_table("courses", ...)`. An empty migration means it
   silently failed — regenerate it. Then `.venv/bin/python -m alembic upgrade head`.

Finally run `backend/.venv/bin/python -m pytest -q` from backend/ and confirm the
existing UC-1 suite is still green. Do not modify UC-1 tests to make them pass.""",
        artifacts=["backend/app/routers/courses.py"],
        verify="cd backend && .venv/bin/python -m pytest -q",
    ),
    # -- 4 -----------------------------------------------------------------
    Phase(
        key="review",
        sdlc=4,
        title="Code Review",
        tools=INSPECT,
        instructions=(
            "You are a strict reviewer. You have NO edit tool: you report defects, "
            "you never fix them. Prefer few high-confidence findings over many "
            "speculative ones. If the diff is clean, say so and approve."
        ),
        prompt="""\
Run `git diff main...HEAD` and `git status --short` to see everything UC-2 added.

Review it with particular attention to:
- Authorization: can a non-owning instructor modify someone else's course? Can a
  learner reach an instructor-only endpoint? Is the check in a dependency or
  copy-pasted into handlers?
- Whether UC-1 auth was reused or partially reimplemented.
- Async correctness: any sync session use, any missing await.
- Whether the Alembic migration actually creates the table.
- Adherence to the flat-module layout.

Return your findings as structured output. Then also write a human-readable
version to reviews/UC-2-review.md.""",
        artifacts=["reviews/UC-2-review.md"],
        schema=Review,
    ),
    # -- 5 -----------------------------------------------------------------
    Phase(
        key="testing",
        sdlc=5,
        title="Testing",
        tools=FULL,
        instructions=(
            "You are a test engineer. A test that passes for the wrong reason is "
            "worse than no test. You must actually RUN the suite, not just write it."
        ),
        prompt="""\
Write backend/tests/test_courses.py matching the style of backend/tests/test_auth.py
(pytest + pytest-asyncio, asyncio_mode auto, httpx AsyncClient, fixtures from
conftest.py).

Cover at minimum:
- instructor creates a course -> 201, status is "draft"
- learner attempts create -> 403
- unauthenticated attempts create -> 401
- owner updates own course -> 200
- OTHER instructor updates someone else's course -> 403   <-- the BOLA case
- publish a valid draft -> 200, status "published"
- publish a course with empty description -> 422
- anyone can read a published course
- delete by non-owner -> 403

Then RUN the suite from backend/:
  `backend/.venv/bin/python -m pytest -q`
Iterate until it is green. If a test fails because the implementation is wrong
(not the test), fix the implementation. Report the final pass/fail count.""",
        artifacts=["backend/tests/test_courses.py"],
        verify="cd backend && .venv/bin/python -m pytest -q",
    ),
    # -- 6 -----------------------------------------------------------------
    Phase(
        key="security",
        sdlc=6,
        title="Security",
        tools=INSPECT,
        instructions=(
            "You are a code reviewer verifying that this project's own access-control "
            "requirements are correctly implemented and tested. This is a routine "
            "internal quality review of our own codebase. Report what you find; do "
            "not change application code."
        ),
        # NB: an earlier version of this prompt was REFUSED by the model. It used
        # words like "probe", "attacker" and "BOLA", which read as a request for
        # offensive security work even though the task is defensive review of our
        # own repo. Rewritten as verification-of-requirements and it complies.
        # This refusal is itself a teaching beat — see 02_speaker_notes.md.
        prompt="""\
Verify that the ownership rules written in docs/UC-2-requirements.md are actually
enforced by the code, and are actually covered by tests.

1. Ownership enforcement. Read backend/app/routers/courses.py and
   backend/app/deps.py. The requirements say only the instructor who owns a course
   may modify it, and that everyone else must receive 403. Confirm each modifying
   endpoint performs that check, and quote the specific line that enforces it. If
   any endpoint is missing the check, say which one.

2. Role enforcement. Confirm instructor-only endpoints reject a learner with 403,
   and that the check lives in a shared dependency rather than being repeated in
   each handler.

3. Test coverage of those rules. Read backend/tests/test_courses.py and list which
   of the above rules have a matching test and which do not.

4. Dependency freshness. Run
   `backend/.venv/bin/python -m pip list --outdated`
   and note any package that is several major versions behind. If the `snyk`
   binary happens to be on PATH, you may also run
   `snyk test --file=backend/requirements.txt` and summarise. Do not install
   anything.

5. Check whether any credential or key material has been left in the working tree
   that should not be committed. Run `git status --short` and flag anything
   suspicious.

Write your findings to reviews/UC-2-security.md as a short report.""",
        artifacts=["reviews/UC-2-security.md"],
    ),
    # -- 7 -----------------------------------------------------------------
    Phase(
        key="documentation",
        sdlc=7,
        title="Documentation",
        tools=FULL,
        instructions="You are a technical writer who can read and write code.",
        prompt="""\
1. Add or improve docstrings on every public function and class you find in
   backend/app/routers/courses.py and on the Course model and schemas. Match the
   docstring style already used in backend/app/routers/auth.py.
2. Ensure each FastAPI route has a `summary=` and a meaningful `response_model`,
   so the generated OpenAPI is useful.
3. Regenerate the OpenAPI document:
   `backend/.venv/bin/python -m scripts.export_openapi` (run from backend/; check
   backend/scripts/export_openapi.py for the exact invocation and output path).
4. Confirm docs/openapi.json now contains the /courses paths.

Do not change any behaviour.""",
        artifacts=["docs/openapi.json"],
    ),
    # -- 8 -----------------------------------------------------------------
    Phase(
        key="cicd",
        sdlc=8,
        title="CI/CD",
        tools=FULL,
        instructions=(
            "You are a build engineer. Workflow YAML must be valid and minimal."
        ),
        prompt="""\
Look at the existing workflows in .github/workflows/ to match house style, then
create .github/workflows/uc2-ci.yml that:

- triggers on pull_request and on push to branches matching 'demo/**'
- sets up Python 3.11
- installs backend/requirements.txt
- runs `python -m pytest -q` from backend/
- has a SECOND job, `sdk-review`, that installs
  `google-antigravity==0.1.10`, and runs `python sdk_pipeline/pipeline.py --only review`
  with `GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}` in env.

Add a comment at the top of the file stating why the second job is possible with
the SDK but NOT with the Antigravity CLI: the CLI has no bring-your-own-key
(there is no ANTIGRAVITY_API_KEY) and needs credentials cached by a prior
interactive login, which a fresh CI runner does not have. The SDK authenticates
from GEMINI_API_KEY, so it runs unattended.

Validate the YAML parses:
  `backend/.venv/bin/python -c "import yaml,sys; yaml.safe_load(open('.github/workflows/uc2-ci.yml'))"`
If pyyaml is unavailable, say so rather than installing it.""",
        artifacts=[".github/workflows/uc2-ci.yml"],
    ),
]


# ---------------------------------------------------------------------------
# COVERAGE — what the SDK does and does not reach. Say this out loud in session.
# ---------------------------------------------------------------------------

COVERAGE = """\
  1 Requirements    FULL      agent authors the spec
  2 Design          PARTIAL   API/data/component contracts yes; Gamma, v0 and
                              Figma are browser SaaS with no SDK path
  3 Development     FULL      model, schemas, guard, router, migration
  4 Code Review     FULL      structured findings — and it runs unattended in CI,
                              which the Antigravity CLI cannot do
  5 Testing         FULL      writes AND runs pytest, iterates to green
  6 Security        FULL      access-control verification + secret hygiene
  7 Documentation   FULL      docstrings + OpenAPI regeneration
  8 CI/CD           FULL      writes the workflow that runs the review agent
  9 Monitoring      NONE      Datadog needs a custom tool + DD_API_KEY; out of
                              scope tonight, described verbally only

  7 of 9 automated end to end. The two gaps are the finding, not a failure:
  they are exactly where Google has no first-party SDK answer.
"""
