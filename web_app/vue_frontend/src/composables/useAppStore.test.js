import { describe, expect, it } from 'vitest'
import { createAppStore } from './useAppStore'

function createMemoryStorage() {
  const values = new Map()

  return {
    getItem(key) {
      return values.has(key) ? values.get(key) : null
    },
    setItem(key, value) {
      values.set(key, String(value))
    },
    removeItem(key) {
      values.delete(key)
    }
  }
}

describe('createAppStore', () => {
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

  it('rejects duplicate usernames without regard to case', () => {
    const store = createAppStore(createMemoryStorage())
    store.saveUser({ id: 'one', username: 'Clinician', displayName: 'One', role: 'doctor' })

    expect(() => store.saveUser({ id: 'two', username: 'clinician', displayName: 'Two', role: 'doctor' })).toThrow('用户名已存在')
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

  it('persists session changes and audit events with the active user', () => {
    const storage = createMemoryStorage()
    const store = createAppStore(storage)

    store.login({ username: 'doctor', role: 'doctor', remember: true })
    store.saveModelSettings({ version: 'v2.0.0' })
    store.logout()

    expect(JSON.parse(storage.getItem('colposcreen:session'))[0].authenticated).toBe(false)
    expect(store.logs.value.some((log) => log.action === 'save-model-settings' && log.username === 'doctor' && log.role === 'doctor')).toBe(true)
  })
})
