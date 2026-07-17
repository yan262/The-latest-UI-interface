export const FOLLOW_UP_STATUSES = Object.freeze(['pending', 'scheduled', 'completed'])

function normalizedText(value) {
  return String(value ?? '').trim()
}

function normalizedKey(value) {
  return normalizedText(value).toLocaleLowerCase()
}

export function normalizePatientInput(input = {}) {
  const age = typeof input.age === 'string' && input.age.trim() !== '' ? Number(input.age) : input.age

  return {
    ...input,
    name: normalizedText(input.name),
    medicalNo: normalizedText(input.medicalNo),
    age,
    phone: normalizedText(input.phone),
    hpvTct: normalizedText(input.hpvTct),
    followUpStatus: input.followUpStatus ?? 'pending'
  }
}

export function validatePatient(input = {}, { patients = [] } = {}) {
  const value = normalizePatientInput(input)

  if (!value.name) return { valid: false, field: 'name', message: '请输入患者姓名', value }
  if (!value.medicalNo) return { valid: false, field: 'medicalNo', message: '请输入病历号', value }
  if (!Number.isInteger(value.age) || value.age < 18 || value.age > 100) {
    return { valid: false, field: 'age', message: '年龄须为 18 至 100 的整数', value }
  }
  if (!FOLLOW_UP_STATUSES.includes(value.followUpStatus)) {
    return { valid: false, field: 'followUpStatus', message: '请选择有效的随访状态', value }
  }
  if (patients.some((patient) => patient.id !== value.id && normalizedKey(patient.medicalNo) === normalizedKey(value.medicalNo))) {
    return { valid: false, field: 'medicalNo', message: '病历号已存在', value }
  }

  return { valid: true, field: null, message: '', value }
}

export function normalizePatientFilters(filters = {}) {
  const status = normalizedKey(filters.status || 'all')

  return {
    keyword: normalizedText(filters.keyword),
    status: status === 'all' || FOLLOW_UP_STATUSES.includes(status) ? status : 'all'
  }
}

export function filterPatients(patients = [], filters = {}) {
  const normalizedFilters = normalizePatientFilters(filters)
  const keyword = normalizedKey(normalizedFilters.keyword)

  return patients.filter((patient) => {
    const matchesKeyword = !keyword ||
      normalizedKey(patient.name).includes(keyword) ||
      normalizedKey(patient.medicalNo).includes(keyword)
    const matchesStatus = normalizedFilters.status === 'all' || patient.followUpStatus === normalizedFilters.status

    return matchesKeyword && matchesStatus
  })
}
