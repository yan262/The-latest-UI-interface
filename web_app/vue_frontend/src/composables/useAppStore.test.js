import { describe, expect, it } from 'vitest'
import { createAppStore } from './useAppStore'

function createMemoryStorage() {
  const values = new Map()
  const failures = new Map()

  return {
    getItem(key) {
      return values.has(key) ? values.get(key) : null
    },
    setItem(key, value) {
      if (failures.has(key)) {
        const failure = failures.get(key)
        failure.remaining -= 1
        if (failure.remaining === 0) {
          failures.delete(key)
          throw failure.error
        }
      }
      values.set(key, String(value))
    },
    removeItem(key) {
      values.delete(key)
    },
    failNextSet(key, error = new Error(`Failed to write ${key}`)) {
      failures.set(key, { remaining: 1, error })
    },
    failSetOnAttempt(key, attempt, error = new Error(`Failed to write ${key}`)) {
      failures.set(key, { remaining: attempt, error })
    }
  }
}

function clone(value) {
  return JSON.parse(JSON.stringify(value))
}

describe('createAppStore', () => {
  it('reseeds empty domain repositories while preserving empty transient state', () => {
    const storage = createMemoryStorage()
    const domainKeys = ['patients', 'records', 'users', 'model-settings', 'logs', 'profile']
    for (const key of [...domainKeys, 'session', 'screening-prefill']) {
      storage.setItem(`colposcreen:${key}`, '[]')
    }

    const store = createAppStore(storage)

    for (const key of domainKeys) {
      expect(JSON.parse(storage.getItem(`colposcreen:${key}`)).length, key).toBeGreaterThan(0)
    }
    expect(store.patients.value.length).toBeGreaterThan(0)
    expect(store.records.value.length).toBeGreaterThan(0)
    expect(store.users.value.length).toBeGreaterThan(0)
    expect(store.modelSettings.value).toBeTruthy()
    expect(store.logs.value.length).toBeGreaterThan(0)
    expect(store.profile.value).toBeTruthy()
    expect(storage.getItem('colposcreen:session')).toBe('[]')
    expect(storage.getItem('colposcreen:screening-prefill')).toBe('[]')
    expect(store.screeningPrefill.value).toBeNull()
  })

  it('rejects duplicate medical numbers', () => {
    const store = createAppStore(createMemoryStorage())
    store.savePatient({ id: '1', medicalNo: 'P001', name: 'First', age: 40 })

    expect(() => store.savePatient({ id: '2', medicalNo: 'p001', name: 'Second', age: 41 })).toThrow('病历号已存在')
  })

  it('adds a diagnosis record and updates the linked patient', () => {
    const store = createAppStore(createMemoryStorage())
    const patient = store.savePatient({ medicalNo: 'P002', name: 'Test Patient', age: 45 })

    store.addRecord({ patientId: patient.id, prediction: 1, createdAt: '2026-07-17T08:00:00.000Z' })

    expect(store.records.value.some((row) => row.patientId === patient.id)).toBe(true)
    expect(store.patients.value.find((row) => row.id === patient.id).followUpStatus).toBe('pending')
  })

  it('atomically saves and links a diagnosis', () => {
    const store = createAppStore(createMemoryStorage())

    const saved = store.saveDiagnosis(
      { medicalNo: 'P014', name: 'Atomic Patient', age: 44 },
      { prediction: 1, patientSnapshot: { medicalNo: 'P014', name: 'Atomic Patient', age: 44 } }
    )

    expect(saved.record.patientId).toBe(saved.patient.id)
    expect(saved.record.patientSnapshot.id).toBe(saved.patient.id)
    expect(store.patients.value.find((row) => row.id === saved.patient.id).followUpStatus).toBe('pending')
    expect(store.records.value.some((row) => row.id === saved.record.id)).toBe(true)
  })

  it('rolls back diagnosis state when the record write fails', () => {
    const storage = createMemoryStorage()
    const store = createAppStore(storage)
    const beforePatients = clone(store.patients.value)
    const beforeRecords = clone(store.records.value)
    const beforeLogs = clone(store.logs.value)
    storage.failNextSet('colposcreen:records', new Error('record write failed'))

    expect(() => store.saveDiagnosis(
      { medicalNo: 'P015', name: 'Rollback Patient', age: 51 },
      { prediction: 1, patientSnapshot: { medicalNo: 'P015', name: 'Rollback Patient', age: 51 } }
    )).toThrow('record write failed')

    expect(store.patients.value).toEqual(beforePatients)
    expect(store.records.value).toEqual(beforeRecords)
    expect(store.logs.value).toEqual(beforeLogs)
    expect(JSON.parse(storage.getItem('colposcreen:patients'))).toEqual(beforePatients)
    expect(JSON.parse(storage.getItem('colposcreen:records'))).toEqual(beforeRecords)
    expect(JSON.parse(storage.getItem('colposcreen:logs'))).toEqual(beforeLogs)
  })

  it('rolls back a persisted record when the follow-up patient write fails', () => {
    const storage = createMemoryStorage()
    const store = createAppStore(storage)
    const beforePatients = clone(store.patients.value)
    const beforeRecords = clone(store.records.value)
    const beforeLogs = clone(store.logs.value)
    storage.failSetOnAttempt('colposcreen:patients', 2, new Error('follow-up write failed'))

    expect(() => store.saveDiagnosis(
      { medicalNo: 'P016', name: 'Follow-up Rollback', age: 46 },
      { prediction: 0, patientSnapshot: { medicalNo: 'P016', name: 'Follow-up Rollback', age: 46 } }
    )).toThrow('follow-up write failed')

    expect(store.patients.value).toEqual(beforePatients)
    expect(store.records.value).toEqual(beforeRecords)
    expect(store.logs.value).toEqual(beforeLogs)
    expect(JSON.parse(storage.getItem('colposcreen:patients'))).toEqual(beforePatients)
    expect(JSON.parse(storage.getItem('colposcreen:records'))).toEqual(beforeRecords)
    expect(JSON.parse(storage.getItem('colposcreen:logs'))).toEqual(beforeLogs)
  })

  it('rolls back persisted diagnosis state when the record audit write fails', () => {
    const storage = createMemoryStorage()
    const store = createAppStore(storage)
    const beforePatients = clone(store.patients.value)
    const beforeRecords = clone(store.records.value)
    const beforeLogs = clone(store.logs.value)
    storage.failSetOnAttempt('colposcreen:logs', 2, new Error('record audit write failed'))

    expect(() => store.saveDiagnosis(
      { medicalNo: 'P017', name: 'Audit Rollback', age: 47 },
      { prediction: 1, patientSnapshot: { medicalNo: 'P017', name: 'Audit Rollback', age: 47 } }
    )).toThrow('record audit write failed')

    expect(store.patients.value).toEqual(beforePatients)
    expect(store.records.value).toEqual(beforeRecords)
    expect(store.logs.value).toEqual(beforeLogs)
    expect(JSON.parse(storage.getItem('colposcreen:patients'))).toEqual(beforePatients)
    expect(JSON.parse(storage.getItem('colposcreen:records'))).toEqual(beforeRecords)
    expect(JSON.parse(storage.getItem('colposcreen:logs'))).toEqual(beforeLogs)
  })

  it('marks normal results completed without replacing a scheduled follow-up', () => {
    const store = createAppStore(createMemoryStorage())
    const completed = store.savePatient({ medicalNo: 'P003', name: 'Completed', age: 45 })
    const scheduled = store.savePatient({ medicalNo: 'P004', name: 'Scheduled', age: 45, followUpStatus: 'scheduled' })

    store.addRecord({ patientId: completed.id, prediction: 0 })
    store.addRecord({ patientId: scheduled.id, prediction: 0 })

    expect(store.patients.value.find((row) => row.id === completed.id).followUpStatus).toBe('completed')
    expect(store.patients.value.find((row) => row.id === scheduled.id).followUpStatus).toBe('scheduled')
  })

  it('keeps record snapshots while clearing their patient references on deletion', () => {
    const store = createAppStore(createMemoryStorage())
    const patient = store.savePatient({ medicalNo: 'P005', name: 'Snapshot', age: 45 })
    const record = store.addRecord({ patientId: patient.id, prediction: 1 })

    store.deletePatient(patient.id)

    expect(store.records.value.find((row) => row.id === record.id)).toMatchObject({
      patientId: null,
      patientName: 'Snapshot',
      medicalNo: 'P005'
    })
  })

  it('reconciles follow-up from remaining records after record deletion', () => {
    const store = createAppStore(createMemoryStorage())
    const patient = store.savePatient({ medicalNo: 'P007', name: 'Mixed Results', age: 45 })
    store.addRecord({ patientId: patient.id, prediction: 0 })
    const abnormal = store.addRecord({ patientId: patient.id, prediction: 1 })

    store.deleteRecord(abnormal.id)

    expect(store.patients.value.find((row) => row.id === patient.id).followUpStatus).toBe('completed')
  })

  it('uses completed when the last linked record is deleted', () => {
    const store = createAppStore(createMemoryStorage())
    const patient = store.savePatient({ medicalNo: 'P008', name: 'Last Record', age: 45 })
    const abnormal = store.addRecord({ patientId: patient.id, prediction: 1 })

    store.deleteRecord(abnormal.id)

    expect(store.patients.value.find((row) => row.id === patient.id).followUpStatus).toBe('completed')
  })

  it('uses pending when an abnormal linked record remains', () => {
    const store = createAppStore(createMemoryStorage())
    const patient = store.savePatient({ medicalNo: 'P013', name: 'Abnormal Remains', age: 45 })
    store.addRecord({ patientId: patient.id, prediction: 1 })
    const normal = store.addRecord({ patientId: patient.id, prediction: 0 })

    store.deleteRecord(normal.id)

    expect(store.patients.value.find((row) => row.id === patient.id).followUpStatus).toBe('pending')
  })

  it('preserves scheduled follow-up while normal linked records remain', () => {
    const store = createAppStore(createMemoryStorage())
    const patient = store.savePatient({
      medicalNo: 'P009',
      name: 'Scheduled Follow-up',
      age: 45,
      followUpStatus: 'scheduled'
    })
    const first = store.addRecord({ patientId: patient.id, prediction: 0 })
    store.addRecord({ patientId: patient.id, prediction: 0 })

    store.deleteRecord(first.id)

    expect(store.patients.value.find((row) => row.id === patient.id).followUpStatus).toBe('scheduled')
  })

  it('reconciles affected patients to completed when clearing records', () => {
    const store = createAppStore(createMemoryStorage())
    const abnormal = store.savePatient({ medicalNo: 'P010', name: 'Abnormal', age: 45 })
    const scheduled = store.savePatient({
      medicalNo: 'P011',
      name: 'Scheduled',
      age: 45,
      followUpStatus: 'scheduled'
    })
    const unaffected = store.savePatient({
      medicalNo: 'P012',
      name: 'Unaffected',
      age: 45,
      followUpStatus: 'scheduled'
    })
    store.addRecord({ patientId: abnormal.id, prediction: 1 })
    store.addRecord({ patientId: scheduled.id, prediction: 0 })

    store.clearRecords()

    expect(store.patients.value.find((row) => row.id === abnormal.id).followUpStatus).toBe('completed')
    expect(store.patients.value.find((row) => row.id === scheduled.id).followUpStatus).toBe('completed')
    expect(store.patients.value.find((row) => row.id === unaffected.id).followUpStatus).toBe('scheduled')
  })

  it('rejects duplicate usernames without regard to case', () => {
    const store = createAppStore(createMemoryStorage())
    store.saveUser({ id: 'one', username: 'Clinician', displayName: 'One', role: 'doctor' })

    expect(() => store.saveUser({ id: 'two', username: 'clinician', displayName: 'Two', role: 'doctor' })).toThrow('用户名已存在')
  })

  it('generates an id when creating a user from a blank form id', () => {
    const store = createAppStore(createMemoryStorage())

    const saved = store.saveUser({
      id: '',
      username: 'Yantao',
      displayName: 'yan',
      role: 'doctor',
      department: '内科',
      enabled: true
    })

    expect(saved.id).toEqual(expect.any(String))
    expect(saved.id).not.toBe('')
    expect(store.users.value).toEqual(expect.arrayContaining([
      expect.objectContaining({ id: saved.id, username: 'Yantao', displayName: 'yan' })
    ]))
  })

  it('persists a new user password for later login validation', () => {
    const store = createAppStore(createMemoryStorage())

    const saved = store.saveUser({
      username: 'doctor-li',
      displayName: 'Li Doctor',
      role: 'doctor',
      department: 'Gynecology',
      enabled: true,
      password: 'li2026pwd'
    })

    expect(saved.password).toBe('li2026pwd')
    expect(store.users.value.find((user) => user.id === saved.id)).toMatchObject({
      username: 'doctor-li',
      password: 'li2026pwd'
    })
  })

  it('sets and clears the one-time screening prefill', () => {
    const store = createAppStore(createMemoryStorage())

    store.setScreeningPrefill({ medicalNo: 'P006', name: 'Prefilled' })
    expect(store.screeningPrefill.value).toEqual({ medicalNo: 'P006', name: 'Prefilled' })
    store.clearScreeningPrefill()
    expect(store.screeningPrefill.value).toBeNull()
    expect(store.logs.value.map((log) => log.action)).toEqual(expect.arrayContaining([
      'set-screening-prefill',
      'clear-screening-prefill'
    ]))
  })

  it('keeps a non-remembered login live without persisting the session', () => {
    const storage = createMemoryStorage()
    const store = createAppStore(storage)

    store.login({ username: 'doctor', role: 'doctor', remember: false })

    expect(store.session.value).toEqual({
      authenticated: true,
      userId: 'user-doctor',
      username: 'doctor',
      role: 'doctor',
      remember: false
    })
    expect(storage.getItem('colposcreen:session')).toBe('[]')
  })

  it('persists a remembered login', () => {
    const storage = createMemoryStorage()
    const store = createAppStore(storage)

    store.login({ username: 'admin', role: 'admin', remember: true })

    expect(JSON.parse(storage.getItem('colposcreen:session'))).toEqual([{
      authenticated: true,
      userId: 'user-admin',
      username: 'admin',
      role: 'admin',
      remember: true
    }])
  })

  it('hydrates a legacy remembered session with a stable user id', () => {
    const storage = createMemoryStorage()
    storage.setItem('colposcreen:session', JSON.stringify([{ authenticated: true, username: 'admin', role: 'admin', remember: true }]))

    const store = createAppStore(storage)

    expect(store.session.value).toMatchObject({
      authenticated: true,
      userId: 'user-admin',
      username: 'admin',
      role: 'admin',
      remember: true
    })
    expect(JSON.parse(storage.getItem('colposcreen:session'))[0].userId).toBe('user-admin')
  })

  it('clears persisted session state on logout', () => {
    const storage = createMemoryStorage()
    const store = createAppStore(storage)

    store.login({ username: 'doctor', role: 'doctor', remember: true })
    store.logout()

    expect(store.session.value.authenticated).toBe(false)
    expect(storage.getItem('colposcreen:session')).toBe('[]')
  })

  it('writes audit events with the active user', () => {
    const storage = createMemoryStorage()
    const store = createAppStore(storage)

    store.login({ username: 'doctor', role: 'doctor', remember: true })
    store.saveModelSettings({ version: 'v2.0.0' })
    store.logout()

    expect(store.logs.value.some((log) => log.action === 'save-model-settings' && log.username === 'doctor' && log.role === 'doctor')).toBe(true)
  })

  it('keeps profile edits scoped to the signed-in user', () => {
    const storage = createMemoryStorage()
    const store = createAppStore(storage)

    store.login({ username: 'doctor', role: 'doctor', remember: false })
    store.saveProfile({ displayName: 'Doctor Profile', department: 'Clinic' })

    store.logout()
    store.login({ username: 'admin', role: 'admin', remember: false })

    expect(store.profile.value.displayName).not.toBe('Doctor Profile')
    store.saveProfile({ displayName: 'Admin Profile', department: 'Administration' })

    store.logout()
    store.login({ username: 'doctor', role: 'doctor', remember: false })

    expect(store.profile.value).toMatchObject({
      displayName: 'Doctor Profile',
      department: 'Clinic'
    })
  })

  it('migrates a legacy unscoped profile only once', () => {
    const storage = createMemoryStorage()
    storage.setItem('colposcreen:profile', JSON.stringify([{
      id: 'profile',
      displayName: 'Legacy Doctor',
      department: 'Legacy Clinic',
      updatedAt: '2026-07-16T00:00:00.000Z'
    }]))
    const store = createAppStore(storage)

    store.login({ username: 'doctor', role: 'doctor', remember: false })
    expect(store.profile.value).toMatchObject({
      userId: 'user-doctor',
      displayName: 'Legacy Doctor',
      department: 'Legacy Clinic'
    })

    store.logout()
    store.login({ username: 'admin', role: 'admin', remember: false })

    expect(store.profile.value).toMatchObject({
      userId: 'user-admin',
      displayName: 'System Admin',
      department: 'Administration'
    })
    expect(JSON.parse(storage.getItem('colposcreen:profile')).some((row) => !row.userId)).toBe(false)
  })
})
