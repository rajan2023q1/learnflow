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
# Verify commands — what each phase must prove after it runs
# ---------------------------------------------------------------------------

# Run from the REPO ROOT, exactly as AGENTS.md tells the agents to. The 22 Aug
# 2026 timing run failed four verifies while every agent reported green: the
# agents obeyed AGENTS.md and ran from the root, this verify ran `cd backend`,
# and the two disagreed — 130 passed vs 40 failed, same code. When the harness
# and the house rule disagree, the harness is wrong.
PYTEST = "backend/.venv/bin/python -m pytest -q"

# Green is not the same as complete. On 22 Aug 2026 four tests written by the
# testing phase disappeared during a later phase and the suite still passed — at
# 124 instead of 128 — so a plain `pytest -q` verify reported success on a
# regression. Any phase running after `testing` checks the COUNT as well, against
# a floor: 124 UC-1 + course tests. Raise the floor when the suite grows.
TEST_FLOOR = 128

PYTEST_WITH_FLOOR = (
    f"{PYTEST} && "
    "n=$(backend/.venv/bin/python -m pytest --collect-only -q "
    "| grep -oE '^[0-9]+ tests? collected' | grep -oE '^[0-9]+') && "
    f'echo "collected $n (floor {TEST_FLOOR})" && [ "$n" -ge {TEST_FLOOR} ]'
)


# The CI phase's own verify. Parsing proves the YAML is well-formed; it says
# nothing about whether the job could run. This asserts the four things the
# 22 Aug 2026 run got wrong.
WORKFLOW_STRUCTURE = (
    "backend/.venv/bin/python -c \""
    "import yaml;"
    "d=yaml.safe_load(open('.github/workflows/uc2-ci.yml'));"
    "s=d['jobs']['sdk-review']['steps'];"
    "r=[x for x in s if 'pipeline.py' in str(x.get('run',''))];"
    "assert len(r)==1, 'expected exactly 1 pipeline.py step, got %d' % len(r);"
    "assert '--yes' in r[0]['run'], 'review step needs --yes';"
    "assert 'LEARNFLOW_REPO' in r[0].get('env',{}), 'review step needs LEARNFLOW_REPO';"
    "assert any(x.get('with',{}).get('fetch-depth')==0 for x in s), "
    "'checkout needs fetch-depth: 0 for git diff main...HEAD';"
    "print('workflow structure ok')\""
)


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

Finally run `backend/.venv/bin/python -m pytest -q` FROM THE REPO ROOT (not from
backend/ — the key paths resolve relative to the root) and confirm the
existing UC-1 suite is still green. Do not modify UC-1 tests to make them pass.""",
        artifacts=["backend/app/routers/courses.py"],
        verify=PYTEST,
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

Then RUN the suite from the REPO ROOT:
  `backend/.venv/bin/python -m pytest -q`
Iterate until it is green. If a test fails because the implementation is wrong
(not the test), fix the implementation. Report the final pass/fail count.""",
        artifacts=["backend/tests/test_courses.py"],
        verify=PYTEST,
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
        # This phase has no EDIT_FILE, so it "cannot change code" — except it has
        # CREATE_FILE and RUN_COMMAND. On 22 Aug 2026 the testing phase's four new
        # tests vanished during this phase (128 -> 124) and nothing noticed until
        # two phases later. Every phase that can touch the workspace re-runs the
        # suite now, whether or not it is supposed to write code.
        verify=PYTEST_WITH_FLOOR,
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
        # "Do not change any behaviour" is an instruction, not a guarantee: this
        # phase holds FULL tools. The suite, and its count, are the guarantee.
        verify=PYTEST_WITH_FLOOR,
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
- has a SECOND job, `sdk-review`, that:
  - checks out with `fetch-depth: 0` — the review agent runs `git diff main...HEAD`
    and the default depth-1 clone has no `main` to diff against
  - sets up Python 3.13 (the version this SDK is verified on; the test job stays
    on 3.11)
  - installs `-r sdk_pipeline/requirements.txt`
  - runs `python sdk_pipeline/pipeline.py --only review --yes` with BOTH
    `GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}` and
    `LEARNFLOW_REPO: ${{ github.workspace }}` in env. Without the second one the
    repo path falls back to a hard-coded local directory and the job exits 2.
    `--yes` skips the human gate; without it the run relies on `input()` raising
    EOFError on a runner with no TTY, which works by accident, not by design.

`sdk_pipeline/` holds a copy of pipeline.py, phases.py and requirements.txt inside
the repo, because a workflow can only run what the runner checked out. If that
directory is not present, say so rather than inventing a path.

Add a comment at the top of the file stating why the second job is possible with
the SDK but NOT with the Antigravity CLI: the CLI has no bring-your-own-key
(there is no ANTIGRAVITY_API_KEY) and needs credentials cached by a prior
interactive login, which a fresh CI runner does not have. The SDK authenticates
from GEMINI_API_KEY, so it runs unattended.

Validate the YAML parses:
  `backend/.venv/bin/python -c "import yaml,sys; yaml.safe_load(open('.github/workflows/uc2-ci.yml'))"`
If pyyaml is unavailable, say so rather than installing it.""",
        artifacts=[".github/workflows/uc2-ci.yml"],
        # Valid YAML is not a working workflow. The 22 Aug 2026 run produced a
        # file that parsed cleanly and could not have run: no LEARNFLOW_REPO, a
        # depth-1 checkout, and a pipeline path that did not exist. This checks
        # the structure the job actually needs.
        verify=WORKFLOW_STRUCTURE,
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
