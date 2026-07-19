import { ref } from 'vue'
import { formatPredictionLabel } from '../domain/formatters'
import { createLocalRepository } from '../services/localRepository'
import { createSeedData } from '../services/seedData'

const DUPLICATE_MEDICAL_NO = '病历号已存在'
const DUPLICATE_USERNAME = '用户名已存在'

function clone(value) {
  return JSON.parse(JSON.stringify(value))
}

function createId() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID()
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`
}

function timestamp() {
  return new Date().toISOString()
}

function normalized(value) {
  return String(value ?? '').trim().toLocaleLowerCase()
}

function first(rows, fallback) {
  return rows[0] ? clone(rows[0]) : clone(fallback)
}

function listOrSeed(repository, seed) {
  const rows = repository.list()
  return rows.length > 0 ? rows : repository.replace(seed)
}

export function createAppStore(storage) {
  const seed = createSeedData()
  const sessionRepository = createLocalRepository('session', seed.session, storage)
  const patientRepository = createLocalRepository('patients', seed.patients, storage)
  const recordRepository = createLocalRepository('records', seed.records, storage)
  const userRepository = createLocalRepository('users', seed.users, storage)
  const modelSettingsRepository = createLocalRepository('model-settings', seed.modelSettings, storage)
  const logRepository = createLocalRepository('logs', seed.logs, storage)
  const profileRepository = createLocalRepository('profile', seed.profile, storage)
  const screeningPrefillRepository = createLocalRepository('screening-prefill', seed.screeningPrefill, storage)

  const session = ref(first(sessionRepository.list(), seed.session[0]))
  const patients = ref(listOrSeed(patientRepository, seed.patients))
  const records = ref(listOrSeed(recordRepository, seed.records))
  const users = ref(listOrSeed(userRepository, seed.users))
  const modelSettings = ref(first(listOrSeed(modelSettingsRepository, seed.modelSettings), seed.modelSettings[0]))
  const logs = ref(listOrSeed(logRepository, seed.logs))
  listOrSeed(profileRepository, seed.profile)
  const profile = ref(null)
  const screeningPrefill = ref(first(screeningPrefillRepository.list(), null))

  function syncRows(target, repository) {
    target.value = repository.list()
  }

  function persistSingleton(target, repository) {
    repository.replace(target.value ? [target.value] : [])
    target.value = first(repository.list(), null)
  }

  function hydrateSessionUserId() {
    if (!session.value?.authenticated || session.value.userId) return
    const currentUser = users.value.find((user) => normalized(user.username) === normalized(session.value.username) && user.role === session.value.role)
    if (!currentUser) return

    session.value = { ...session.value, userId: currentUser.id }
    if (session.value.remember) persistSingleton(session, sessionRepository)
  }

  function fallbackProfileUserId() {
    if (session.value?.userId) return session.value.userId
    const currentUser = users.value.find((user) => normalized(user.username) === normalized(session.value.username) && user.role === session.value.role)
    return currentUser?.id ?? 'user-doctor'
  }

  function selectProfile() {
    const userId = fallbackProfileUserId()
    const rows = profileRepository.list()
    const existing = rows.find((row) => row.userId === userId)
    if (existing) {
      profile.value = clone(existing)
      return profile.value
    }

    const legacy = rows.find((row) => !row.userId)
    if (legacy) {
      const migrated = profileRepository.upsert({ ...legacy, id: `profile-${userId}`, userId })
      if (legacy.id !== migrated.id) profileRepository.remove(legacy.id)
      profile.value = clone(migrated)
      return profile.value
    }

    const currentUser = users.value.find((user) => user.id === userId)
    const saved = profileRepository.upsert({
      id: `profile-${userId}`,
      userId,
      displayName: currentUser?.displayName ?? session.value.username ?? '医护用户',
      department: currentUser?.department ?? '',
      updatedAt: timestamp()
    })
    profile.value = clone(saved)
    return profile.value
  }

  function reconcilePatientFollowUp(patientIds) {
    const affectedIds = new Set(patientIds.filter(Boolean))
    if (affectedIds.size === 0) return

    const now = timestamp()
    let changed = false
    const nextPatients = patients.value.map((patient) => {
      if (!affectedIds.has(patient.id)) return patient

      const linkedRecords = records.value.filter((record) => record.patientId === patient.id)
      const hasAbnormal = linkedRecords.some((record) => (
        Number(record.prediction) === 1 || normalized(record.predictionLabel) === 'abnormal'
      ))
      const followUpStatus = hasAbnormal
        ? 'pending'
        : linkedRecords.length > 0 && patient.followUpStatus === 'scheduled'
          ? 'scheduled'
          : 'completed'

      if (patient.followUpStatus === followUpStatus) return patient
      changed = true
      return { ...patient, followUpStatus, updatedAt: now }
    })

    if (changed) {
      patientRepository.replace(nextPatients)
      syncRows(patients, patientRepository)
    }
  }

  hydrateSessionUserId()
  selectProfile()

  function addLog(event = {}) {
    const entry = {
      ...event,
      id: event.id ?? createId(),
      timestamp: event.timestamp ?? timestamp(),
      username: session.value.username,
      role: session.value.role,
      module: event.module ?? 'system',
      action: event.action ?? 'update',
      status: event.status ?? 'success',
      detail: event.detail ?? ''
    }
    const saved = logRepository.upsert(entry)
    syncRows(logs, logRepository)
    return saved
  }

  function login(credentials = {}) {
    const username = String(credentials.username ?? '').trim()
    const user = users.value.find((row) => normalized(row.username) === normalized(username) && row.role === (credentials.role ?? 'doctor'))
    session.value = {
      authenticated: true,
      userId: user?.id ?? credentials.userId ?? '',
      username,
      role: credentials.role ?? 'doctor',
      remember: Boolean(credentials.remember)
    }
    if (session.value.remember) persistSingleton(session, sessionRepository)
    else sessionRepository.clear()
    addLog({ module: 'session', action: 'login', detail: 'User signed in' })
    selectProfile()
    return clone(session.value)
  }

  function logout() {
    addLog({ module: 'session', action: 'logout', detail: 'User signed out' })
    session.value = { authenticated: false, userId: '', username: '', role: 'doctor', remember: false }
    sessionRepository.clear()
    selectProfile()
    return clone(session.value)
  }

  function savePatient(input = {}) {
    const id = input.id ?? createId()
    const medicalNo = String(input.medicalNo ?? '').trim()
    if (patients.value.some((patient) => patient.id !== id && normalized(patient.medicalNo) === normalized(medicalNo))) {
      throw new Error(DUPLICATE_MEDICAL_NO)
    }

    const current = patients.value.find((patient) => patient.id === id)
    const now = timestamp()
    const patient = {
      ...current,
      ...input,
      id,
      medicalNo,
      createdAt: input.createdAt ?? current?.createdAt ?? now,
      updatedAt: input.updatedAt ?? now,
      followUpStatus: input.followUpStatus ?? current?.followUpStatus ?? 'pending'
    }
    const saved = patientRepository.upsert(patient)
    syncRows(patients, patientRepository)
    addLog({ module: 'patients', action: 'save-patient', detail: medicalNo })
    return saved
  }

  function deletePatient(id) {
    const removed = patientRepository.remove(id)
    if (!removed) return null

    const nextRecords = records.value.map((record) => (
      record.patientId === id ? { ...record, patientId: null } : record
    ))
    recordRepository.replace(nextRecords)
    syncRows(patients, patientRepository)
    syncRows(records, recordRepository)
    addLog({ module: 'patients', action: 'delete-patient', detail: removed.medicalNo })
    return removed
  }

  function addRecord(input = {}) {
    const patient = patients.value.find((row) => row.id === input.patientId)
    const prediction = Number(input.prediction) === 1 ? 1 : 0
    const record = {
      ...input,
      id: input.id ?? createId(),
      patientId: input.patientId ?? null,
      patientName: input.patientName ?? patient?.name ?? '',
      medicalNo: input.medicalNo ?? patient?.medicalNo ?? '',
      prediction,
      predictionLabel: input.predictionLabel ?? formatPredictionLabel(prediction),
      thumbnails: input.thumbnails ?? [],
      createdAt: input.createdAt ?? timestamp()
    }
    const saved = recordRepository.upsert(record)
    syncRows(records, recordRepository)

    if (patient) {
      const followUpStatus = prediction === 1
        ? 'pending'
        : patient.followUpStatus === 'scheduled' ? 'scheduled' : 'completed'
      patientRepository.upsert({ ...patient, followUpStatus, updatedAt: timestamp() })
      syncRows(patients, patientRepository)
    }

    addLog({ module: 'records', action: 'add-record', detail: record.medicalNo })
    return saved
  }

  function saveDiagnosis(patientInput = {}, recordInput = {}) {
    const snapshot = {
      repositories: {
        patients: patientRepository.list(),
        records: recordRepository.list(),
        logs: logRepository.list()
      },
      refs: {
        patients: clone(patients.value),
        records: clone(records.value),
        logs: clone(logs.value)
      }
    }

    try {
      const patient = savePatient(patientInput)
      const patientSnapshot = {
        ...patient,
        ...(recordInput.patientSnapshot ?? {}),
        id: patient.id
      }
      const record = addRecord({
        ...recordInput,
        patientId: patient.id,
        patientName: recordInput.patientName ?? patientSnapshot.name ?? patient.name ?? '',
        medicalNo: recordInput.medicalNo ?? patientSnapshot.medicalNo ?? patient.medicalNo ?? '',
        patientSnapshot
      })
      return { patient, record }
    } catch (error) {
      let rollbackError = null
      for (const [repository, rows] of [
        [patientRepository, snapshot.repositories.patients],
        [recordRepository, snapshot.repositories.records],
        [logRepository, snapshot.repositories.logs]
      ]) {
        try {
          repository.replace(rows)
        } catch (restoreError) {
          rollbackError ??= restoreError
        }
      }
      patients.value = clone(snapshot.refs.patients)
      records.value = clone(snapshot.refs.records)
      logs.value = clone(snapshot.refs.logs)
      if (rollbackError) error.rollbackError = rollbackError
      throw error
    }
  }

  function deleteRecord(id) {
    const removed = recordRepository.remove(id)
    if (!removed) return null
    syncRows(records, recordRepository)
    reconcilePatientFollowUp([removed.patientId])
    addLog({ module: 'records', action: 'delete-record', detail: removed.medicalNo })
    return removed
  }

  function clearRecords() {
    const affectedPatientIds = records.value.map((record) => record.patientId)
    recordRepository.clear()
    syncRows(records, recordRepository)
    reconcilePatientFollowUp(affectedPatientIds)
    addLog({ module: 'records', action: 'clear-records', detail: 'All records cleared' })
  }

  function saveUser(input = {}) {
    const id = String(input.id ?? '').trim() || createId()
    const username = String(input.username ?? '').trim()
    if (users.value.some((user) => user.id !== id && normalized(user.username) === normalized(username))) {
      throw new Error(DUPLICATE_USERNAME)
    }

    const current = users.value.find((user) => user.id === id)
    const user = {
      ...current,
      ...input,
      id,
      username,
      enabled: input.enabled ?? current?.enabled ?? true,
      createdAt: input.createdAt ?? current?.createdAt ?? timestamp()
    }
    const saved = userRepository.upsert(user)
    syncRows(users, userRepository)
    addLog({ module: 'users', action: 'save-user', detail: username })
    return saved
  }

  function toggleUser(id, enabled) {
    const current = users.value.find((user) => user.id === id)
    if (!current) return null

    const saved = userRepository.upsert({ ...current, enabled: enabled ?? !current.enabled })
    syncRows(users, userRepository)
    addLog({ module: 'users', action: 'toggle-user', detail: saved.username })
    return saved
  }

  function saveModelSettings(input = {}) {
    const settings = {
      ...modelSettings.value,
      ...input,
      id: modelSettings.value?.id ?? 'model-settings',
      updatedAt: input.updatedAt ?? timestamp(),
      updatedBy: session.value.username
    }
    const saved = modelSettingsRepository.upsert(settings)
    modelSettings.value = saved
    addLog({ module: 'model-settings', action: 'save-model-settings', detail: settings.version ?? '' })
    return saved
  }

  function saveProfile(input = {}) {
    const userId = fallbackProfileUserId()
    const current = selectProfile()
    const saved = profileRepository.upsert({
      ...current,
      ...input,
      id: current?.id ?? `profile-${userId}`,
      userId,
      updatedAt: input.updatedAt ?? timestamp()
    })
    profile.value = saved
    addLog({ module: 'profile', action: 'save-profile', detail: saved.displayName ?? '' })
    return saved
  }

  function setScreeningPrefill(value) {
    screeningPrefill.value = clone(value)
    persistSingleton(screeningPrefill, screeningPrefillRepository)
    addLog({ module: 'screening', action: 'set-screening-prefill', detail: screeningPrefill.value.medicalNo ?? '' })
    return clone(screeningPrefill.value)
  }

  function clearScreeningPrefill() {
    screeningPrefill.value = null
    persistSingleton(screeningPrefill, screeningPrefillRepository)
    addLog({ module: 'screening', action: 'clear-screening-prefill', detail: '' })
  }

  return {
    session,
    patients,
    records,
    users,
    modelSettings,
    logs,
    profile,
    screeningPrefill,
    login,
    logout,
    savePatient,
    deletePatient,
    addRecord,
    saveDiagnosis,
    deleteRecord,
    clearRecords,
    saveUser,
    toggleUser,
    saveModelSettings,
    saveProfile,
    addLog,
    setScreeningPrefill,
    clearScreeningPrefill
  }
}

let appStore

export function useAppStore() {
  if (!appStore) appStore = createAppStore()
  return appStore
}
