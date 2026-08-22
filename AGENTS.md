# Project rules for AI agents

- LearnFlow: FastAPI + SQLAlchemy backend, React 19 + TypeScript + Tailwind
  frontend. Alembic for migrations.
- ALWAYS use the virtual environment for anything that imports the app:
  `backend/.venv/bin/python -m alembic ...`, `backend/.venv/bin/python -m pytest ...`
  A bare `alembic` command runs on the wrong interpreter and writes an EMPTY
  migration while exiting successfully.
- Reuse the existing auth dependency `get_current_user` from `backend/app/deps.py`.
  Do NOT write new authentication.
- Never commit secrets. `.env` stays local.
- Run `backend/.venv/bin/python -m pytest -q` after any change under `backend/`.
- Match the existing code style; do not reformat files you did not change.
