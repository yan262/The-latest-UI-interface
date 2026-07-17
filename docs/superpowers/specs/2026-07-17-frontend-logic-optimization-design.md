# Cervical Screening Frontend Logic Optimization

## Goal

Turn the existing Vue 3 demonstration interface into a coherent, feature-complete local workflow while keeping AI inference connected to the existing FastAPI service. Administrative data remains browser-local for this phase, but all persistence is accessed through a service boundary that can later be replaced by HTTP repositories.

## Scope

The optimization covers login, the medical workbench, AI screening, screening records, patient files, the administrator dashboard, user management, model configuration, audit logs, and the personal center. It preserves the approved clinical admin visual direction and focuses visual changes on information density, states, dialogs, drawers, tables, and responsive behavior.

Real authentication, database persistence, server-side RBAC, and new backend CRUD endpoints are outside this phase. The existing `/api/predict` and `/api/model_info` contracts remain the only required backend dependencies.

## Architecture

`App.vue` becomes an application shell responsible for session state, role-aware navigation, theme state, model health, and rendering the active view. Each functional page moves to an independent component under `src/views`.

Shared domain state is exposed through composables under `src/composables`. Persistence is implemented by repositories under `src/services`, with a narrow API for sessions, patients, screening records, users, model settings, logs, and profile data. The initial repositories use `localStorage`; page components do not access `localStorage` directly.

Pure validation, filtering, formatting, and record-building functions live under `src/utils`. These functions are tested independently. Components use Element Plus for forms, validation feedback, dialogs, drawers, confirmation prompts, pagination, and loading states.

## Local Data Model

### Session

- `authenticated`: boolean
- `role`: `doctor` or `admin`
- `username`: string
- `remember`: boolean

The demonstration credentials are `doctor / 123456` and `admin / 123456`. The captcha is generated locally and compared case-insensitively. Login requires acceptance of the research-use notice.

### Patient

- `id`: stable UUID
- `medicalNo`: unique medical record number
- `name`: patient name
- `age`: integer from 18 to 100
- `phone`: optional string
- `hpvTct`: optional screening note
- `followUpStatus`: `pending`, `scheduled`, or `completed`
- `createdAt`, `updatedAt`: ISO timestamps

### Screening Record

- `id`: stable UUID
- `patientId`: optional patient reference
- `patientName`, `medicalNo`: diagnosis-time snapshots
- `prediction`: `0` or `1`
- `predictionLabel`: `Normal` or `Abnormal`
- `normalProb`, `abnormalProb`: normalized values from 0 to 1
- `inferenceTime`: seconds
- `imageCount`: integer
- `thumbnails`: compressed data URLs suitable for local history
- `createdAt`: ISO timestamp

### User

- `id`, `username`, `displayName`
- `role`: `doctor` or `admin`
- `department`
- `enabled`: boolean
- `createdAt`, `lastLoginAt`

### Model Settings

- `modelName`, `version`
- `abnormalThreshold`: number from 0.1 to 0.9
- `minimumImages`: 3
- `maximumImages`: 4
- `updatedAt`, `updatedBy`

### Audit Log

- `id`, `timestamp`, `username`, `role`
- `module`, `action`, `status`, `detail`

## Page Behavior

### Login

Validate required username and password, exact demonstration credentials, captcha, and notice acceptance. Successful login restores the appropriate default page, writes a login audit event, and only persists the session when remember-login is enabled. Logout clears session state and returns to login.

### Medical Workbench

Derive today's screening count, abnormal rate, average inference time, pending abnormal reviews, recent records, and follow-up reminders from shared state. Quick actions navigate to screening, records, and patient files. Empty states direct the user to the relevant first action.

### AI Screening

Bind the patient form to real reactive state. A known medical record number can fill patient information; a new patient can be created during successful diagnosis. Require a patient name and medical number before inference. Accept only JPEG and PNG files up to 10 MB, reject duplicates, cap the selection at four, and require three to four valid images before enabling diagnosis.

Send repeated `files` fields to `/api/predict`. Normalize backend values, validate that probabilities are finite and in range, render the result chart, create the screening record, update the linked patient's latest status, and write an audit event. Prevent repeated submission while inference is active. Preserve the current full-screen image preview and TXT export.

### Screening Records

Provide keyword, result, and date filters with reset and pagination. A detail drawer shows diagnosis, probabilities, metadata, and thumbnails. Users can preview images, export a record, and delete a record after confirmation. Clearing all history also requires confirmation.

### Patient Files

Provide search and follow-up status filters with pagination. Users can create, edit, view, and delete patients through validated dialogs and drawers. Medical record numbers are unique. A patient drawer includes demographics, follow-up status, and all linked screening records. Starting a screening from a patient pre-fills the screening page.

### Administrator Pages

The dashboard derives user, screening, abnormal-rate, model-availability, and recent-activity metrics from shared data. User management supports search, create, edit, enable/disable, and password-reset simulation. Model settings support validated threshold and version changes with a reset action. Every mutation writes an audit entry. Logs support keyword, module, status, and date filters plus a detail drawer.

### Personal Center

Display role and account information. Allow editing display name and department, changing the demonstration password with confirmation validation, and selecting theme preference. Profile and password changes write audit events.

## Cross-Page Data Flow

Repositories load seeded demo data only when no saved dataset exists. Shared composables expose reactive collections and mutation methods. A successful diagnosis updates records, patient data, dashboard metrics, workbench metrics, and audit logs without a reload. Navigation can carry a small prefill payload from patient files to AI screening, then clear it after consumption.

## Error Handling

- Form errors are attached to fields and focus the first invalid control.
- Destructive actions use confirmation dialogs.
- Repository parsing failures fall back to seeded data and show one warning.
- Backend timeout, network failure, malformed responses, and HTTP errors produce actionable messages.
- Model service unavailability does not block access to local management pages.
- Empty tables and filtered-no-result states include a relevant action or reset control.

## Visual Direction

Keep the existing C-style clinical administration shell: white and cool gray work surfaces, clear blue primary actions, muted pink gynecology accents, and coral reserved for abnormal results. The distinctive element remains the clinical scan rail and image film strip. Dense management surfaces use compact tables and drawers instead of additional decorative cards. Cards retain a maximum 8 px radius, typography remains restrained, and all interactive controls receive visible keyboard focus.

## Responsive Behavior

Desktop and notebook layouts are primary. Below 1180 px, multi-column content collapses to fewer columns and tables allow horizontal scrolling. The sidebar can collapse. Dialog widths use viewport constraints, patient forms wrap without overlapping, and fixed-format image thumbnails maintain stable aspect ratios.

## Testing And Verification

Use Vitest for pure logic and repository tests. Cover login validation, file validation metadata, record normalization, filters, unique medical numbers, persistence fallback, and derived statistics. Component-level risk is checked through the production build and browser interaction at desktop and notebook viewport sizes.

The completion gate is:

1. All automated tests pass.
2. `npm run build` exits successfully.
3. Login, role switching, patient-to-screening prefill, diagnosis-to-history persistence, record filtering/detail/deletion, user mutations, model settings, logs, profile updates, theme switching, and logout are manually verified.

## Migration Path

When FastAPI CRUD endpoints are available, replace local repository implementations with Axios repositories that preserve the same method signatures. Components and composables should not require behavior changes. Server authentication and RBAC can then replace the demonstration session service independently.
