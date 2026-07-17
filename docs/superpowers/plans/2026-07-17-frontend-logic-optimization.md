# Frontend Logic Optimization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Convert the existing cervical screening demonstration frontend into a coherent local business workflow while retaining real FastAPI AI inference.

**Architecture:** Reduce `App.vue` to a role-aware application shell, move each page into `src/views`, and expose reactive domain state from a single composable backed by typed local repositories. Keep `/api/predict` and `/api/model_info` behind an inference service so local CRUD repositories can later be replaced independently with FastAPI implementations.

**Tech Stack:** Vue 3.5, Vite 6, Element Plus 2.9, Axios 1.7, ECharts 5.5, Tailwind CSS 3.4, Vitest 2.x.

## Global Constraints

- Preserve the approved C-style clinical administration layout and existing light/dark themes.
- Accept only JPEG/PNG images up to 10 MB, cap selection at four, and require three to four images for inference.
- Keep cards at 8 px radius or less and reserve coral warning styling for abnormal results.
- Store local management data through repository APIs; page components must not call `localStorage` directly.
- Keep `/api/predict` and `/api/model_info` as the only required backend endpoints.
- Support desktop and notebook layouts, with responsive behavior below 1180 px.

---

### Task 1: Test Harness And Pure Domain Utilities

**Files:**
- Modify: `web_app/vue_frontend/package.json`
- Create: `web_app/vue_frontend/src/domain/constants.js`
- Create: `web_app/vue_frontend/src/domain/validators.js`
- Create: `web_app/vue_frontend/src/domain/formatters.js`
- Create: `web_app/vue_frontend/src/domain/statistics.js`
- Test: `web_app/vue_frontend/src/domain/domain.test.js`

**Interfaces:**
- Produces: `validateLogin(form, captcha)`, `validateImageMeta(file, selected)`, `normalizePrediction(data, imageCount)`, `filterRecords(records, filters)`, `deriveDashboardStats(records, users)`.

- [ ] **Step 1: Add Vitest and write failing domain tests**

```js
import { describe, expect, it } from 'vitest'
import { validateLogin, validateImageMeta, normalizePrediction } from './validators'
import { filterRecords, deriveDashboardStats } from './statistics'

describe('domain behavior', () => {
  it('rejects an invalid demonstration login', () => {
    expect(validateLogin({ username: 'doctor', password: 'bad', captcha: '8A5K', agree: true }, '8A5K')).toEqual({ field: 'password', message: '账号或密码错误' })
  })
  it('rejects duplicate images and a fifth image', () => {
    const selected = [{ name: 'a.jpg', size: 100, lastModified: 1 }]
    expect(validateImageMeta({ name: 'a.jpg', type: 'image/jpeg', size: 100, lastModified: 1 }, selected).code).toBe('duplicate')
    expect(validateImageMeta({ name: 'e.jpg', type: 'image/jpeg', size: 100, lastModified: 5 }, Array(4).fill(selected[0])).code).toBe('limit')
  })
  it('normalizes and validates prediction probabilities', () => {
    expect(normalizePrediction({ prediction_label: 'Abnormal', normal_prob: 0.2, abnormal_prob: 0.8, inference_time: 1 }, 4).prediction).toBe(1)
    expect(() => normalizePrediction({ normal_prob: 2, abnormal_prob: -1 }, 3)).toThrow('预测概率格式异常')
  })
  it('filters by keyword and result', () => {
    const rows = [{ patientName: '张华', medicalNo: 'P1', prediction: 1 }, { patientName: '李敏', medicalNo: 'P2', prediction: 0 }]
    expect(filterRecords(rows, { keyword: 'P1', result: 'abnormal' })).toHaveLength(1)
  })
  it('derives record statistics', () => {
    expect(deriveDashboardStats([{ prediction: 1 }, { prediction: 0 }], [{ enabled: true }]).abnormalRate).toBe(50)
  })
})
```

- [ ] **Step 2: Run tests and verify RED**

Run: `cd web_app/vue_frontend && npm test -- --run src/domain/domain.test.js`

Expected: FAIL because the domain modules do not exist.

- [ ] **Step 3: Implement constants, validation, filtering, normalization, and statistics**

Implement exact credential constants for `doctor / 123456` and `admin / 123456`; return `{ valid: true }` or `{ field, message }` from login validation. Image identity is `${name}:${size}:${lastModified}`. Prediction normalization accepts snake_case backend fields, coerces finite numbers, requires both probabilities in `[0, 1]`, and returns camelCase fields.

- [ ] **Step 4: Run tests and build**

Run: `cd web_app/vue_frontend && npm test -- --run src/domain/domain.test.js && npm run build`

Expected: all domain tests PASS and Vite exits 0.

- [ ] **Step 5: Commit**

```bash
git add web_app/vue_frontend/package.json web_app/vue_frontend/package-lock.json web_app/vue_frontend/src/domain
git commit -m "test: add frontend domain behavior"
```

### Task 2: Local Repositories And Reactive Application Store

**Files:**
- Create: `web_app/vue_frontend/src/services/localRepository.js`
- Create: `web_app/vue_frontend/src/services/inferenceService.js`
- Create: `web_app/vue_frontend/src/services/seedData.js`
- Create: `web_app/vue_frontend/src/composables/useAppStore.js`
- Test: `web_app/vue_frontend/src/services/localRepository.test.js`
- Test: `web_app/vue_frontend/src/composables/useAppStore.test.js`

**Interfaces:**
- Consumes: domain functions from Task 1.
- Produces: `createLocalRepository(key, seed)`, `inferenceService.getModelInfo()`, `inferenceService.predict(files)`, and singleton `useAppStore()` methods `login`, `logout`, `savePatient`, `deletePatient`, `addRecord`, `deleteRecord`, `clearRecords`, `saveUser`, `toggleUser`, `saveModelSettings`, `saveProfile`, `addLog`, `setScreeningPrefill`.

- [ ] **Step 1: Write failing repository and store tests**

```js
it('falls back to seed data when persisted JSON is corrupt', () => {
  storage.setItem('patients', '{broken')
  expect(createLocalRepository('patients', [{ id: 'seed' }], storage).list()).toEqual([{ id: 'seed' }])
})

it('rejects duplicate medical numbers', () => {
  const store = createAppStore(memoryStorage)
  store.savePatient({ id: '1', medicalNo: 'P001', name: '甲', age: 40 })
  expect(() => store.savePatient({ id: '2', medicalNo: 'P001', name: '乙', age: 41 })).toThrow('病历号已存在')
})

it('adds a diagnosis record and updates the linked patient', () => {
  const store = createAppStore(memoryStorage)
  const patient = store.savePatient({ medicalNo: 'P002', name: '测试患者', age: 45 })
  store.addRecord({ patientId: patient.id, prediction: 1, createdAt: '2026-07-17T08:00:00.000Z' })
  expect(store.records.value).toHaveLength(1)
  expect(store.patients.value[0].followUpStatus).toBe('pending')
})
```

- [ ] **Step 2: Run tests and verify RED**

Run: `cd web_app/vue_frontend && npm test -- --run src/services/localRepository.test.js src/composables/useAppStore.test.js`

Expected: FAIL with missing repository/store modules.

- [ ] **Step 3: Implement storage and store mutations**

Use namespaced keys prefixed with `colposcreen:`. Repositories expose `list()`, `replace(rows)`, `upsert(row)`, `remove(id)`, and `clear()`. Seed only absent or corrupt keys. Store mutations update Vue refs synchronously, persist immediately, create UUIDs/timestamps, and append audit logs containing the active username and role.

- [ ] **Step 4: Implement inference service**

`predict(files)` appends repeated `files` entries to `FormData`, posts to `/api/predict` with a 60 second timeout, and returns raw response data. `getModelInfo()` performs `GET /api/model_info` with a four second timeout.

- [ ] **Step 5: Run repository/store tests and full test suite**

Run: `cd web_app/vue_frontend && npm test -- --run`

Expected: all tests PASS.

- [ ] **Step 6: Commit**

```bash
git add web_app/vue_frontend/src/services web_app/vue_frontend/src/composables
git commit -m "feat: add local frontend data store"
```

### Task 3: Application Shell And Validated Login

**Files:**
- Create: `web_app/vue_frontend/src/components/AppSidebar.vue`
- Create: `web_app/vue_frontend/src/components/AppTopbar.vue`
- Create: `web_app/vue_frontend/src/views/LoginView.vue`
- Modify: `web_app/vue_frontend/src/App.vue`
- Modify: `web_app/vue_frontend/src/styles.css`

**Interfaces:**
- Consumes: session, profile, model health, theme, and navigation methods from `useAppStore()`.
- Produces: role-aware shell events `navigate(pageKey)`, `toggle-theme`, `show-help`, and `logout`.

- [ ] **Step 1: Add a failing login validation case for captcha and agreement**

```js
expect(validateLogin({ username: 'doctor', password: '123456', captcha: 'bad', agree: true }, '8A5K').field).toBe('captcha')
expect(validateLogin({ username: 'doctor', password: '123456', captcha: '8A5K', agree: false }, '8A5K').field).toBe('agree')
```

- [ ] **Step 2: Run the focused test and verify RED, then complete validation**

Run: `cd web_app/vue_frontend && npm test -- --run src/domain/domain.test.js`

Expected before implementation: FAIL on captcha/agreement; after implementation: PASS.

- [ ] **Step 3: Build LoginView and shell components**

Use Element Plus form rules, a locally regenerated four-character captcha, role selector, remember-login checkbox, visible demo-account hint, Enter-to-login, and field-specific errors. The sidebar renders only menus allowed for the active role. The topbar exposes model health, theme, help, profile, and logout controls with tooltips.

- [ ] **Step 4: Rewrite App.vue as orchestration only**

Remove all inline `defineComponent` page implementations and the unused `LegacyScreeningPage`. Keep page selection, help dialog, view props/events, and the shared store. Restore the last page only when it is valid for the current role; otherwise use `workbench` for doctors and `admin-dashboard` for administrators.

- [ ] **Step 5: Run tests and build**

Run: `cd web_app/vue_frontend && npm test -- --run && npm run build`

Expected: all tests PASS and build exits 0.

- [ ] **Step 6: Commit**

```bash
git add web_app/vue_frontend/src/App.vue web_app/vue_frontend/src/components web_app/vue_frontend/src/views/LoginView.vue web_app/vue_frontend/src/styles.css
git commit -m "refactor: split application shell and login"
```

### Task 4: Screening Workflow And Patient Linkage

**Files:**
- Modify: `web_app/vue_frontend/src/components/ScreeningPage.vue`
- Create: `web_app/vue_frontend/src/domain/recordFactory.js`
- Test: `web_app/vue_frontend/src/domain/recordFactory.test.js`

**Interfaces:**
- Consumes: `patients`, `screeningPrefill`, `savePatient`, `addRecord`, `clearScreeningPrefill`, `inferenceService.predict`, and Task 1 validators.
- Produces: persisted screening records with patient snapshots and compressed thumbnail data URLs.

- [ ] **Step 1: Write failing record factory tests**

```js
it('creates a diagnosis-time patient snapshot', () => {
  const record = createScreeningRecord({ prediction: 1, normalProb: 0.1, abnormalProb: 0.9, inferenceTime: 0.8, imageCount: 3 }, { id: 'p1', name: '张华', medicalNo: 'P001' }, ['thumb'])
  expect(record).toMatchObject({ patientId: 'p1', patientName: '张华', medicalNo: 'P001', predictionLabel: 'Abnormal', thumbnails: ['thumb'] })
})
```

- [ ] **Step 2: Verify RED, implement factory, and verify GREEN**

Run: `cd web_app/vue_frontend && npm test -- --run src/domain/recordFactory.test.js`

Expected: missing module failure, then PASS after implementation.

- [ ] **Step 3: Bind patient and image forms**

Use reactive fields `name`, `age`, `medicalNo`, `examDate`, and `hpvTct`. Prefill by navigation payload or exact medical number match. Disable diagnosis until patient name/medical number are present and exactly three or four valid unique images are selected. Keep stable image slots and revoke all object URLs when removed or unmounted.

- [ ] **Step 4: Connect inference and persistence**

Call `inferenceService.predict`, pass the response through `normalizePrediction`, create/update the patient, generate thumbnails, create the record, call `store.addRecord`, render ECharts after `nextTick`, and show specific timeout/network/malformed-response messages. Export patient and diagnosis fields in UTF-8 TXT.

- [ ] **Step 5: Run tests and build**

Run: `cd web_app/vue_frontend && npm test -- --run && npm run build`

Expected: all tests PASS and build exits 0.

- [ ] **Step 6: Commit**

```bash
git add web_app/vue_frontend/src/components/ScreeningPage.vue web_app/vue_frontend/src/domain
git commit -m "feat: complete linked AI screening workflow"
```

### Task 5: Workbench And Screening Records

**Files:**
- Create: `web_app/vue_frontend/src/views/WorkbenchView.vue`
- Create: `web_app/vue_frontend/src/views/RecordsView.vue`
- Create: `web_app/vue_frontend/src/components/RecordDetailDrawer.vue`
- Modify: `web_app/vue_frontend/src/App.vue`
- Test: `web_app/vue_frontend/src/domain/statistics.test.js`

**Interfaces:**
- Consumes: reactive records/patients, `filterRecords`, derived statistics, `deleteRecord`, `clearRecords`, and navigation.
- Produces: events `open-screening`, `open-records`, `open-patients`; record detail/export/delete behavior.

- [ ] **Step 1: Write failing date and combined-filter tests**

```js
it('filters records by inclusive date range and keyword', () => {
  const rows = [{ patientName: '张华', medicalNo: 'P1', prediction: 1, createdAt: '2026-07-17T08:00:00.000Z' }]
  expect(filterRecords(rows, { keyword: '张', result: 'all', dates: ['2026-07-17', '2026-07-17'] })).toHaveLength(1)
})
```

- [ ] **Step 2: Verify RED, implement inclusive local-date filtering, verify GREEN**

Run: `cd web_app/vue_frontend && npm test -- --run src/domain/statistics.test.js`

Expected: FAIL before date support and PASS afterward.

- [ ] **Step 3: Implement data-driven workbench**

Show today's count, abnormal rate, average inference time, pending reviews, up to five recent records, and follow-up reminders. All quick actions and rows navigate to their corresponding page or detail state.

- [ ] **Step 4: Implement records table and detail drawer**

Add keyword/result/date filters, reset, ten-row pagination, abnormal/normal tags, thumbnail preview, TXT export, confirmed single deletion, and confirmed history clearing. Distinguish empty history from no filtered results.

- [ ] **Step 5: Run full tests and build, then commit**

Run: `cd web_app/vue_frontend && npm test -- --run && npm run build`

```bash
git add web_app/vue_frontend/src/views/WorkbenchView.vue web_app/vue_frontend/src/views/RecordsView.vue web_app/vue_frontend/src/components/RecordDetailDrawer.vue web_app/vue_frontend/src/App.vue web_app/vue_frontend/src/domain
git commit -m "feat: add interactive workbench and records"
```

### Task 6: Patient File Management

**Files:**
- Create: `web_app/vue_frontend/src/views/PatientsView.vue`
- Create: `web_app/vue_frontend/src/components/PatientFormDialog.vue`
- Create: `web_app/vue_frontend/src/components/PatientDetailDrawer.vue`
- Modify: `web_app/vue_frontend/src/App.vue`
- Test: `web_app/vue_frontend/src/domain/patients.test.js`

**Interfaces:**
- Consumes: patients, records, `savePatient`, `deletePatient`, and `setScreeningPrefill`.
- Produces: validated patient CRUD and `start-screening(patient)` navigation.

- [ ] **Step 1: Write failing patient validation/filter tests**

```js
expect(validatePatient({ name: '', medicalNo: 'P1', age: 45 }).field).toBe('name')
expect(validatePatient({ name: '张华', medicalNo: 'P1', age: 10 }).field).toBe('age')
expect(filterPatients([{ name: '张华', medicalNo: 'P1', followUpStatus: 'pending' }], { keyword: 'P1', status: 'pending' })).toHaveLength(1)
```

- [ ] **Step 2: Verify RED, implement patient helpers, verify GREEN**

Run: `cd web_app/vue_frontend && npm test -- --run src/domain/patients.test.js`

- [ ] **Step 3: Implement patient list, form, and detail drawer**

Provide keyword/status filters, reset, pagination, create/edit validation, unique medical-number feedback, confirmed deletion, demographics, follow-up status, and linked record timeline. Deleting a patient keeps historical record snapshots but clears their `patientId` reference.

- [ ] **Step 4: Implement patient-to-screening handoff**

Set the prefill payload, navigate to `screening`, and consume the payload once inside `ScreeningPage`.

- [ ] **Step 5: Run tests/build and commit**

Run: `cd web_app/vue_frontend && npm test -- --run && npm run build`

```bash
git add web_app/vue_frontend/src/views/PatientsView.vue web_app/vue_frontend/src/components/PatientFormDialog.vue web_app/vue_frontend/src/components/PatientDetailDrawer.vue web_app/vue_frontend/src/App.vue web_app/vue_frontend/src/domain
git commit -m "feat: add patient file workflow"
```

### Task 7: Administrator Workflows

**Files:**
- Create: `web_app/vue_frontend/src/views/AdminDashboardView.vue`
- Create: `web_app/vue_frontend/src/views/UserManagementView.vue`
- Create: `web_app/vue_frontend/src/views/ModelSettingsView.vue`
- Create: `web_app/vue_frontend/src/views/AuditLogsView.vue`
- Create: `web_app/vue_frontend/src/components/UserFormDialog.vue`
- Create: `web_app/vue_frontend/src/components/LogDetailDrawer.vue`
- Modify: `web_app/vue_frontend/src/App.vue`
- Test: `web_app/vue_frontend/src/domain/admin.test.js`

**Interfaces:**
- Consumes: users, records, logs, model settings and all corresponding store mutations.
- Produces: user CRUD/status/reset actions, persisted model settings, audit filters/details, and derived admin metrics.

- [ ] **Step 1: Write failing user/model validation tests**

```js
expect(validateUser({ username: '', displayName: '医生', role: 'doctor' }).field).toBe('username')
expect(validateModelSettings({ version: 'v2', abnormalThreshold: 1.2 }).field).toBe('abnormalThreshold')
```

- [ ] **Step 2: Verify RED, implement admin validators, verify GREEN**

Run: `cd web_app/vue_frontend && npm test -- --run src/domain/admin.test.js`

- [ ] **Step 3: Implement dashboard and user management**

Derive all dashboard values from store state. Add user keyword/role/status filters, pagination, create/edit dialog, confirmed enable/disable, and password-reset simulation. Prevent disabling the currently signed-in administrator and prevent duplicate usernames.

- [ ] **Step 4: Implement model settings and logs**

Provide validated model name/version/threshold controls, save and reset confirmation, and last-updated metadata. Logs support keyword/module/status/date filters, pagination, and detail drawer. Every administrator mutation must call `addLog`.

- [ ] **Step 5: Run tests/build and commit**

Run: `cd web_app/vue_frontend && npm test -- --run && npm run build`

```bash
git add web_app/vue_frontend/src/views web_app/vue_frontend/src/components/UserFormDialog.vue web_app/vue_frontend/src/components/LogDetailDrawer.vue web_app/vue_frontend/src/App.vue web_app/vue_frontend/src/domain
git commit -m "feat: complete administrator workflows"
```

### Task 8: Personal Center, Responsive Polish, And End-To-End Verification

**Files:**
- Create: `web_app/vue_frontend/src/views/ProfileView.vue`
- Modify: `web_app/vue_frontend/src/App.vue`
- Modify: `web_app/vue_frontend/src/styles.css`
- Modify: `web_app/vue_frontend/src/components/ScreeningPage.vue`
- Modify: `web_app/vue_frontend/README.md`

**Interfaces:**
- Consumes: current profile/session, `saveProfile`, `changePassword`, theme selection, and logout.
- Produces: completed profile workflow and verified application handoff documentation.

- [ ] **Step 1: Add failing password validation tests**

```js
expect(validatePasswordChange({ currentPassword: 'bad', newPassword: '12345678', confirmPassword: '12345678' }, '123456').field).toBe('currentPassword')
expect(validatePasswordChange({ currentPassword: '123456', newPassword: '12345678', confirmPassword: 'different' }, '123456').field).toBe('confirmPassword')
```

- [ ] **Step 2: Verify RED, implement password validation, verify GREEN**

Run: `cd web_app/vue_frontend && npm test -- --run src/domain/admin.test.js`

- [ ] **Step 3: Implement personal center**

Add account summary, editable display name/department form, current/new/confirmed password form, theme preference, success feedback, and audit events. Keep username and role read-only.

- [ ] **Step 4: Apply responsive and accessibility pass**

At 1440x900 and 1180x768, ensure no overlap, clipped controls, or large unused right regions. Add horizontal table wrappers below 1180 px, viewport-constrained dialogs/drawers, visible `:focus-visible`, stable image aspect ratios, reduced-motion handling, and dark-mode coverage for all new surfaces.

- [ ] **Step 5: Update README and run final automated verification**

Document demo credentials, startup commands, local-data reset key prefix, real backend requirement, and feature map.

Run: `cd web_app/vue_frontend && npm test -- --run && npm run build`

Expected: all tests PASS; Vite build exits 0.

- [ ] **Step 6: Run browser verification**

Start: `cd web_app/vue_frontend && npm run dev`

Verify doctor login, invalid login feedback, three-image diagnosis gating, patient-to-screening prefill, simulated successful diagnosis against the mock or real backend, history detail/filter/export/delete, patient CRUD, admin login, user mutation, model setting persistence, log creation/filtering, profile update, theme switching, notebook viewport, and logout.

- [ ] **Step 7: Commit**

```bash
git add web_app/vue_frontend/src/views/ProfileView.vue web_app/vue_frontend/src/App.vue web_app/vue_frontend/src/styles.css web_app/vue_frontend/src/components/ScreeningPage.vue web_app/vue_frontend/README.md
git commit -m "feat: finish frontend workflow optimization"
```
