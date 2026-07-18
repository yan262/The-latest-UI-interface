# ColpoScreen Deployable System Design

## Goal

Upgrade the current local demonstration application into a single-machine deployable cervical colposcopy AI screening system. The system should keep the existing Vue clinical administration interface and real Swin-Transformer inference endpoint, while moving authentication, users, patients, screening records, model settings, and audit logs from browser-local storage to a FastAPI-backed SQLite database.

## Scope

This phase targets a reliable laboratory or workstation deployment, not a hospital-wide multi-server platform. The deployable version must run with:

- FastAPI backend.
- SQLite database file managed by the backend.
- JWT-based login.
- Password hashing.
- Role-aware API authorization for `doctor` and `admin`.
- Existing Swin-Transformer inference through `/api/predict`.
- Vue frontend served either by Vite during development or by FastAPI static files after build.

The following are intentionally outside this phase:

- MySQL/PostgreSQL deployment.
- HTTPS certificate automation.
- Distributed file storage.
- Multi-tenant institution management.
- Full clinical compliance workflow.
- DICOM/PACS integration.

## Current State

The backend currently provides:

- `/api/predict`
- `/api/health`
- `/api/model_info`
- Static file mounting for the frontend directory.

The frontend currently provides complete screens for:

- Login.
- Medical workbench.
- AI screening.
- Screening records.
- Patient files.
- Admin dashboard.
- User management.
- Model settings.
- Audit logs.
- Personal center.

Most frontend business data is stored through `localStorage` repositories under `src/services` and coordinated by `src/composables/useAppStore.js`. This is suitable for demonstration but not for deployment because data is browser-bound, passwords are not securely stored, and authorization is enforced only on the client.

## Recommended Architecture

Use a layered FastAPI backend:

- `backend_server.py` remains the application entry point and owns model loading, app creation, CORS, and route inclusion.
- A new database module owns SQLite connection setup, schema creation, and seed data.
- A new security module owns password hashing, JWT creation, JWT verification, and role checks.
- API route modules expose authentication, users, patients, records, logs, model settings, and profile endpoints.
- The existing `/api/predict` endpoint remains the model inference endpoint, but successful frontend workflows will save prediction results through record APIs.

Use the existing Vue pages with a new API-backed store:

- Replace browser-local repository calls with Axios calls.
- Keep existing page components and visual structure.
- Keep local UI-only state such as theme, sidebar collapsed state, active page, upload previews, and temporary form state in the browser.
- Store the access token in browser storage for this single-machine deployment phase.

## Backend Data Model

### User

- `id`: string primary key.
- `username`: unique, normalized for duplicate checks.
- `display_name`: text.
- `role`: `doctor` or `admin`.
- `department`: text.
- `password_hash`: text.
- `enabled`: boolean.
- `created_at`: ISO timestamp.
- `updated_at`: ISO timestamp.
- `last_login_at`: nullable ISO timestamp.

Default seed users:

- `admin / 123456`, role `admin`, department `Administration`.
- `doctor / 123456`, role `doctor`, department `Gynecology`.

### Patient

- `id`: string primary key.
- `medical_no`: unique.
- `name`: text.
- `age`: integer.
- `phone`: nullable text.
- `hpv_tct`: nullable text.
- `follow_up_status`: `pending`, `scheduled`, or `completed`.
- `created_at`: ISO timestamp.
- `updated_at`: ISO timestamp.

### Screening Record

- `id`: string primary key.
- `patient_id`: nullable foreign key.
- `patient_name`: diagnosis-time snapshot.
- `medical_no`: diagnosis-time snapshot.
- `prediction`: 0 or 1.
- `prediction_label`: `Normal` or `Abnormal`.
- `normal_prob`: float from 0 to 1.
- `abnormal_prob`: float from 0 to 1.
- `inference_time`: float seconds.
- `image_count`: integer.
- `risk_level`: nullable text.
- `model_checkpoint`: nullable text.
- `operator_user_id`: nullable user id.
- `operator_username`: nullable username snapshot.
- `created_at`: ISO timestamp.

Thumbnails may remain frontend-only in this phase unless the user later wants saved image evidence. The production-leaning default is to save metadata and prediction result, not raw medical images, to avoid expanding privacy and storage scope before it is needed.

### Audit Log

- `id`: string primary key.
- `timestamp`: ISO timestamp.
- `user_id`: nullable.
- `username`: text snapshot.
- `role`: text snapshot.
- `module`: text.
- `action`: text.
- `status`: `success` or `failed`.
- `detail`: text.

Logs are written by the backend for login, logout-equivalent token events where applicable, user changes, patient changes, record changes, model settings changes, and failed protected operations.

### Model Settings

- `id`: fixed `model-settings`.
- `model_name`: text.
- `version`: text.
- `abnormal_threshold`: float from 0.1 to 0.9.
- `minimum_images`: 3 or 4.
- `maximum_images`: 3 or 4, not below minimum.
- `updated_at`: ISO timestamp.
- `updated_by`: username snapshot.

These settings are administrative metadata for the deployed app. They do not change the loaded PyTorch checkpoint unless a later phase introduces controlled model switching.

### Profile

Profiles can be represented by editable fields on the user row:

- `display_name`
- `department`

The personal center will read and update the authenticated user through `/api/me`.

## Backend API Design

### Auth

- `POST /api/auth/login`
  - Body: `username`, `password`, `role`, `remember`.
  - Response: `access_token`, `token_type`, `user`.
  - Behavior: validate enabled user, verify password hash, update `last_login_at`, write audit log.

- `GET /api/auth/me`
  - Auth required.
  - Response: current user without password hash.

### Users

Admin only:

- `GET /api/users`
- `POST /api/users`
- `PUT /api/users/{id}`
- `PATCH /api/users/{id}/enabled`
- `POST /api/users/{id}/reset-password`

Rules:

- Usernames are unique case-insensitively.
- Creating a user requires an initial password of at least 6 characters.
- Editing a user does not require a password.
- Reset password sets the password to `123456` for this phase.
- Current admin cannot disable their own account.

### Patients

Doctor and admin:

- `GET /api/patients`
- `POST /api/patients`
- `PUT /api/patients/{id}`
- `DELETE /api/patients/{id}`

Rules:

- `medical_no` is unique case-insensitively.
- Deleting a patient clears linked record references but keeps record snapshots.
- Patient follow-up status is reconciled after linked record changes.

### Records

Doctor and admin:

- `GET /api/records`
- `POST /api/records`
- `GET /api/records/{id}`
- `DELETE /api/records/{id}`
- `DELETE /api/records`

Rules:

- Record creation accepts a patient payload or existing patient id plus normalized prediction data.
- The backend writes operator and model metadata snapshots.
- Record deletion reconciles affected patient follow-up status.
- Clearing records requires admin role or remains doctor-allowed only if the current demo behavior needs to be preserved. The recommended deployment default is admin-only.

### Model Settings

Admin only:

- `GET /api/model-settings`
- `PUT /api/model-settings`

Doctor and admin:

- Existing `/api/model_info` remains readable.

### Audit Logs

Admin only:

- `GET /api/logs`
- `GET /api/logs/{id}`

Filtering may be performed in the frontend in the first deployable phase after fetching logs. Server-side query filters can be added if log volume grows.

## Frontend Migration Design

### API Client

Create a focused API client layer under `src/services`:

- `apiClient.js`: Axios instance, base URL, token attachment, 401 handling.
- `authApi.js`: login and current user.
- `usersApi.js`
- `patientsApi.js`
- `recordsApi.js`
- `logsApi.js`
- `modelSettingsApi.js`

### Store

Refactor `useAppStore.js` into an async API-backed store while keeping the current component-facing method names as much as possible:

- `login(credentials)` becomes async and stores token plus session user.
- `loadInitialData()` fetches patients, records, users if admin, logs if admin, model settings, and profile.
- `savePatient`, `deletePatient`, `saveDiagnosis`, `deleteRecord`, `clearRecords`, `saveUser`, `toggleUser`, `saveModelSettings`, and `saveProfile` call backend APIs.

The frontend should keep existing pure domain functions for client-side validation, filtering, formatting, and display calculations. Backend validation becomes the source of truth, while frontend validation remains a usability layer.

### Error Handling

- 401 response clears session and returns to login.
- 403 displays a role permission message and leaves the current page stable.
- 422/400 maps backend validation detail to form messages where possible.
- Network failure shows a backend unavailable message.
- Inference failure keeps selected images and patient form values so the user can retry.

## Security Design

Use `passlib[bcrypt]` for password hashing and `python-jose[cryptography]` for JWT.

Environment variables:

- `COLPOSCREEN_SECRET_KEY`: required in production, defaults to a development value with a warning.
- `COLPOSCREEN_DATABASE_URL`: default `sqlite:///./colposcreen.db`.
- `COLPOSCREEN_ACCESS_TOKEN_MINUTES`: default `480`.
- `COLPOSCREEN_CORS_ORIGINS`: default local development origins.

JWT payload:

- `sub`: user id.
- `username`
- `role`
- `exp`

All protected endpoints use the token, load the current user from the database, reject disabled users, and enforce role requirements.

## Deployment Design

Development:

1. Start backend with `python backend_server.py`.
2. Start frontend with `npm run dev`.
3. Frontend requests `/api/*` through the dev server proxy or same-origin setup.

Single-machine deployment:

1. Build frontend with `npm run build`.
2. Copy or serve `dist` from FastAPI.
3. Start backend with `uvicorn backend_server:app --host 0.0.0.0 --port 8000`.
4. SQLite database file is created on first startup if missing.
5. Default users are seeded only when no users exist.

## Migration Strategy

Implement in stages:

1. Backend foundation: database schema, password hashing, JWT auth, seed users, auth endpoints.
2. Backend business APIs: users, patients, records, logs, model settings.
3. Frontend auth API migration: login, token handling, session restore.
4. Frontend data API migration: replace local repository calls with backend calls.
5. Prediction persistence: keep `/api/predict`, then save normalized result through backend records API.
6. Deployment documentation and production build serving.

Each stage must remain runnable and testable before moving to the next stage.

## Testing Plan

Backend tests:

- Auth accepts seeded users and rejects wrong passwords.
- Disabled users cannot log in.
- JWT-protected endpoint rejects missing or invalid tokens.
- Admin-only endpoint rejects doctor role.
- User creation hashes password and does not expose hash.
- Patient medical number uniqueness is enforced.
- Record creation updates patient follow-up status.
- Deleting records reconciles patient follow-up status.
- Audit logs are written for successful mutations.

Frontend tests:

- Login calls auth API and stores authenticated session.
- 401 clears session.
- User management calls backend reset-password API.
- Patient and record pages render API data.
- Existing filtering and visual grouping tests continue to pass.

Manual verification:

- Build frontend successfully.
- Start backend with empty database and confirm seed users exist.
- Log in as doctor and create a patient-backed diagnosis.
- Log in as admin and create, disable, and reset a user.
- Restart backend and confirm data persists.

## Open Decisions

The first implementation will use SQLite unless the user explicitly chooses MySQL/PostgreSQL before work begins.

Record thumbnails and original uploaded medical images will not be persisted in this first deployable phase. This keeps the deployment simpler and avoids adding medical-image storage policy before the core system is stable.

Clearing all screening records should become admin-only in the deployable default, but this can be relaxed if the user wants doctors to keep the current demo behavior.
