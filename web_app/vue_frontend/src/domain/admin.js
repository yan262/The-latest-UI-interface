function normalized(value) {
  return String(value ?? '').trim().toLocaleLowerCase()
}

function dateBoundary(value, endOfDay = false) {
  if (typeof value !== 'string') return null
  const match = value.match(/^(\d{4})-(\d{2})-(\d{2})$/)
  if (!match) return null

  const [, year, month, day] = match
  const boundary = new Date(Number(year), Number(month) - 1, Number(day))
  if (Number.isNaN(boundary.getTime())) return null
  if (endOfDay) boundary.setHours(23, 59, 59, 999)
  return boundary
}

function matchesDates(value, dates) {
  if (!Array.isArray(dates) || dates.length !== 2 || (!dates[0] && !dates[1])) return true
  const timestamp = new Date(value)
  if (Number.isNaN(timestamp.getTime())) return false

  const start = dateBoundary(dates[0])
  const end = dateBoundary(dates[1], true)
  return (!start || timestamp >= start) && (!end || timestamp <= end)
}

function isAbnormal(record) {
  return Number(record?.prediction) === 1 || normalized(record?.predictionLabel) === 'abnormal'
}

function toBooleanStatus(value) {
  if (value === 'enabled') return true
  if (value === 'disabled') return false
  return null
}

function validatePassword(value) {
  if (!value.password) return { valid: false, field: 'password', message: '请输入初始密码' }
  if (value.password.length < 6) return { valid: false, field: 'password', message: '密码至少 6 位' }
  if (value.password !== value.confirmPassword) return { valid: false, field: 'confirmPassword', message: '两次输入的密码不一致' }
  return { valid: true }
}

export function validateUser(input = {}, users = []) {
  const value = {
    ...input,
    username: String(input.username ?? '').trim(),
    displayName: String(input.displayName ?? '').trim(),
    department: String(input.department ?? '').trim(),
    password: String(input.password ?? ''),
    confirmPassword: String(input.confirmPassword ?? '')
  }

  if (!value.username) return { valid: false, field: 'username', message: '请输入用户名' }
  if (users.some((user) => user.id !== value.id && normalized(user.username) === normalized(value.username))) {
    return { valid: false, field: 'username', message: '用户名已存在' }
  }
  if (!value.displayName) return { valid: false, field: 'displayName', message: '请输入显示名称' }
  if (!['doctor', 'admin'].includes(value.role)) return { valid: false, field: 'role', message: '请选择医生或管理员角色' }
  if (!value.department) return { valid: false, field: 'department', message: '请输入所属科室' }
  if (typeof value.enabled !== 'boolean') return { valid: false, field: 'enabled', message: '请选择启用状态' }

  const isCreating = !String(value.id ?? '').trim()
  if (isCreating) {
    const passwordResult = validatePassword(value)
    if (!passwordResult.valid) return passwordResult
  }

  const { confirmPassword, ...safeValue } = value
  if (!isCreating && !safeValue.password) delete safeValue.password
  return { valid: true, value: safeValue }
}

export function validateAdminUserSave(input = {}, users = [], session = {}) {
  const result = validateUser(input, users)
  if (!result.valid) return result

  const originalUser = users.find((user) => user.id === result.value.id) ?? result.value
  const matchesSessionId = Boolean(session.userId && originalUser.id === session.userId)
  const matchesSessionUsername = !session.userId && normalized(originalUser.username) === normalized(session.username)
  const isCurrentAdmin = session.role === 'admin' && (matchesSessionId || matchesSessionUsername)
  if (isCurrentAdmin && result.value.enabled === false) {
    return {
      valid: false,
      field: 'enabled',
      message: '不能停用当前已登录的管理员账号，请使用其他管理员账号执行此操作'
    }
  }

  return result
}

export function validateModelSettings(input = {}) {
  const value = {
    ...input,
    modelName: String(input.modelName ?? '').trim(),
    version: String(input.version ?? '').trim(),
    abnormalThreshold: Number(input.abnormalThreshold),
    minimumImages: Number(input.minimumImages ?? 3),
    maximumImages: Number(input.maximumImages ?? 4)
  }

  if (!value.modelName) return { valid: false, field: 'modelName', message: '请输入模型名称' }
  if (!value.version) return { valid: false, field: 'version', message: '请输入模型版本' }
  if (!Number.isFinite(value.abnormalThreshold) || value.abnormalThreshold < 0.1 || value.abnormalThreshold > 0.9) {
    return { valid: false, field: 'abnormalThreshold', message: '异常阈值需在 0.1 至 0.9 之间' }
  }
  if (![3, 4].includes(value.minimumImages)) {
    return { valid: false, field: 'minimumImages', message: '最少图像数只能为 3 或 4' }
  }
  if (![3, 4].includes(value.maximumImages) || value.maximumImages < value.minimumImages) {
    return { valid: false, field: 'maximumImages', message: '最多图像数需为 3-4，且不能小于最少图像数' }
  }

  return { valid: true, value }
}

export function filterUsers(users = [], filters = {}) {
  const keyword = normalized(filters.keyword)
  const role = filters.role ?? 'all'
  const enabled = toBooleanStatus(filters.enabled)

  return users.filter((user) => {
    const matchesKeyword = !keyword || [user.username, user.displayName, user.department].some((value) => normalized(value).includes(keyword))
    return matchesKeyword && (role === 'all' || user.role === role) && (enabled === null || user.enabled === enabled)
  })
}

export function filterAuditLogs(logs = [], filters = {}) {
  const keyword = normalized(filters.keyword)
  const module = filters.module ?? 'all'
  const status = filters.status ?? 'all'

  return logs.filter((log) => {
    const matchesKeyword = !keyword || [log.username, log.module, log.action, log.detail].some((value) => normalized(value).includes(keyword))
    return matchesKeyword && (module === 'all' || log.module === module) && (status === 'all' || log.status === status) && matchesDates(log.timestamp, filters.dates)
  })
}

export function deriveAdminStatistics(records = [], users = [], patients = [], logs = [], modelSettings = null, modelHealth = null) {
  const safeRecords = Array.isArray(records) ? records : []
  const safeUsers = Array.isArray(users) ? users : []
  const safePatients = Array.isArray(patients) ? patients : []
  const safeLogs = Array.isArray(logs) ? logs : []
  const totalScreenings = safeRecords.length
  const totalUsers = safeUsers.length
  const enabledUsers = safeUsers.filter((user) => user.enabled === true).length

  return {
    totalScreenings,
    totalUsers,
    enabledUsers,
    abnormalRate: totalScreenings === 0 ? 0 : (safeRecords.filter(isAbnormal).length / totalScreenings) * 100,
    pendingPatients: safePatients.filter((patient) => patient.followUpStatus === 'pending').length,
    modelAvailable: Boolean(modelSettings?.modelName && modelSettings?.version && modelHealth?.status === 'ok'),
    recentActivity: [...safeLogs].sort((first, second) => new Date(second?.timestamp || 0) - new Date(first?.timestamp || 0)).slice(0, 5),
    roleDistribution: {
      admin: safeUsers.filter((user) => user.role === 'admin').length,
      doctor: safeUsers.filter((user) => user.role === 'doctor').length
    }
  }
}
