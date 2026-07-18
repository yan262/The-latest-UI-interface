# Task 2 Report

Status: DONE_WITH_CONCERNS

## Files changed

- `web_app/database.py`
- `web_app/users_repository.py`
- `web_app/tests/test_database.py`

## Tests run

- `python -m pytest tests/test_database.py -q` from `web_app`: expected RED collection failure, `ModuleNotFoundError: No module named 'database'`.
- `python -m pip install --target .tmp-task2-deps "passlib[bcrypt]>=1.7.4" "python-jose[cryptography]>=3.3.0"`: succeeded, but selected `bcrypt 5.0.0`, which is incompatible with `passlib 1.7.4` in this environment.
- `$env:PYTHONPATH = Join-Path (Get-Location) '..\\.tmp-task2-deps'; python -m pytest tests/test_database.py -q` from `web_app`: 3 failed due to the temporary `passlib`/`bcrypt 5.0.0` incompatibility.
- `python -m pip install --target .tmp-task2-deps-legacy "passlib[bcrypt]>=1.7.4" "bcrypt<4" "python-jose[cryptography]>=3.3.0"`: succeeded.
- `$env:PYTHONPATH = Join-Path (Get-Location) '..\\.tmp-task2-deps-legacy'; python -m pytest tests/test_database.py -q` from `web_app`: 3 passed.
- `$env:PYTHONPATH = Join-Path (Get-Location) '..\\.tmp-task2-deps-legacy'; python -m pytest tests/test_security.py -q` from `web_app`: 3 passed.
- `$env:PYTHONPATH = Join-Path (Get-Location) '..\\.tmp-task2-deps-legacy'; python -m pytest tests -q` from `web_app`: 6 passed.
- `git diff --check`: passed.

Temporary dependency directories were removed after verification.

## Commit hashes

- `7e0c932 Add SQLite user database foundation`

## Self-review notes

- Implemented the exact schema, seed accounts, bcrypt hashing through `hash_password`, idempotent initialization, and repository behavior from the brief.
- No frontend files, auth routes, or `backend_server.py` were modified.
- Concern: the active environment lacks the declared `passlib` and `python-jose` packages, and the newest available bcrypt selected by pip is incompatible with passlib 1.7.4. Verification used a temporary local environment with `bcrypt<4`; production dependency installation should pin or otherwise constrain bcrypt compatibility.

## Review Fix Report

### Fix status

FIXED

### Files changed

- `web_app/database.py`
- `web_app/requirements.txt`
- `web_app/tests/test_database.py`

### Tests run

- `$env:PYTHONPATH = Join-Path (Get-Location) '..\\.tmp-task2-deps-legacy'; python -m pytest tests/test_database.py::test_initialize_database_seeds_missing_default_user_in_partially_populated_database -q` from `web_app`: RED, 1 failed because the existing early return left `doctor` as `None`.
- `$env:PYTHONPATH = Join-Path (Get-Location) '..\\.tmp-task2-deps-legacy'; python -m pytest tests/test_database.py::test_initialize_database_seeds_missing_default_user_in_partially_populated_database -q` from `web_app`: GREEN, 1 passed.
- `$env:PYTHONPATH = Join-Path (Get-Location) '..\\.tmp-task2-deps-legacy'; python -m pytest tests -q` from `web_app`: 7 passed.
- `$env:PYTHONPATH = Join-Path (Get-Location) '..\\.tmp-task2-deps-legacy'; python -m pytest tests/test_security.py -q` from `web_app`: 3 passed.
- `Select-String -Path requirements.txt -Pattern '^passlib\\[bcrypt\\]>=1\\.7\\.4$','^bcrypt<5$'` from `web_app`: both dependency bounds found.
- `git diff --check`: passed.

### New commit hash

`212c3c8 Fix Task 2 seed recovery and bcrypt bound`

### Self-review notes

- Default accounts are now seeded independently with conflict-safe `insert or ignore`, so a partially populated database is repaired without duplicating existing users.
- Added the explicit `bcrypt<5` compatibility bound for `passlib[bcrypt]>=1.7.4`.
- Changes remain scoped to Task 2 backend database tests/logic and the requested dependency bound; no frontend files or auth routes were touched.

## Review Fix Report: Shared In-Memory Database

### Fix status

FIXED

### Files changed

- `web_app/database.py`
- `web_app/tests/test_database.py`

### Tests run

- `$env:PYTHONPATH = (Join-Path (Get-Location) '.tmp-task2-deps-legacy'); python -m pytest tests/test_database.py::test_initialize_database_preserves_schema_and_seed_users_for_memory_connections -q` from `web_app`: RED, 1 failed with `sqlite3.OperationalError: no such table: users` before the production fix.
- `$env:PYTHONPATH = (Join-Path (Get-Location) '.tmp-task2-deps-legacy'); python -m pytest tests/test_database.py::test_initialize_database_preserves_schema_and_seed_users_for_memory_connections -q` from `web_app`: GREEN, 1 passed after the production fix.
- `$env:PYTHONPATH = (Join-Path (Get-Location) '.tmp-task2-deps-legacy'); python -m pytest tests/test_database.py -q` from `web_app`: 5 passed.
- `$env:PYTHONPATH = (Join-Path (Get-Location) '.tmp-task2-deps-legacy'); python -m pytest tests -q` from `web_app`: 8 passed.
- `git diff --check`: passed.

### New commit hash

`10015074bb378b937967fd5fd49d9642bbcb40aa`

### Self-review notes

- `":memory:"` now maps to a process-local named shared-memory SQLite URI, and a module-level keeper connection remains open so schema and seed data survive subsequent test connections.
- File-backed database paths continue using the original filesystem-backed SQLite behavior.
- Password hashing and conflict-safe seed insertion are unchanged.
- No frontend files, auth routes, `backend_server.py`, or unrelated user changes were modified.
