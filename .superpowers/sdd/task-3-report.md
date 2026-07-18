# Task 3 Report

Status: DONE_WITH_CONCERNS

## Files changed

- `web_app/auth_schemas.py`
- `web_app/auth_routes.py`
- `web_app/backend_server.py`
- `web_app/tests/test_auth_api.py`
- `.superpowers/sdd/task-3-report.md`

## Tests run

1. `python -m pytest tests/test_auth_api.py -q`
   - Result: collection failed because the active environment did not have `fastapi` installed.
2. `python -m pip install --target .task3-deps -r requirements.txt`
   - Result: installed the declared dependencies into the temporary local `web_app/.task3-deps` verification directory. The command was retried after the first installation attempt did not complete.
3. `$env:PYTHONPATH = "$(Join-Path (Get-Location) '.task3-deps');$(Split-Path (Get-Location) -Parent)"; python -m pytest tests/test_auth_api.py -q`
   - Result: `4 passed, 4 warnings in 3.80s`.
4. `$env:PYTHONPATH = "$(Join-Path (Get-Location) '.task3-deps');$(Split-Path (Get-Location) -Parent)"; python -m pytest tests -q`
   - Result: `12 passed, 4 warnings in 7.97s`.
5. `git diff --check`
   - Result: passed with no whitespace errors.

## Commit hashes

- `d17e1dcd5776246748ed016abbfc0fc0dbc2e5a1` (`feat: add backend auth API foundation`)

## Self-review notes

- Auth login, bearer-token lookup, disabled-user invalidation, and admin-only access match the required API behavior.
- `create_app(database_path, load_static)` registers auth and existing inference endpoints while avoiding model loading during API tests.
- PyTorch/model/inference imports are deferred so the factory remains importable when the ML runtime is unavailable; production `load_model()` retains the original inference setup.
- The initial RED run could not reach the expected missing-`create_app` failure because FastAPI and then PyTorch were unavailable in the active environment. The temporary dependency path made the required API suite executable; the final suite passes.
- The four final warnings are upstream/deprecation warnings from the installed FastAPI/Pydantic/TestClient versions and the required `@app.on_event("startup")` pattern.
