function normalizedText(value) {
  return String(value ?? '').toLocaleLowerCase()
}

function isAbnormal(record) {
  return Number(record?.prediction) === 1 || normalizedText(record?.predictionLabel) === 'abnormal'
}

export function normalizeRecordFilters(filters = {}) {
  return {
    ...filters,
    dates: Array.isArray(filters?.dates) ? filters.dates : []
  }
}

function localDateBoundary(value, endOfDay = false) {
  if (typeof value !== 'string') return null
  const match = value.match(/^(\d{4})-(\d{2})-(\d{2})$/)
  if (!match) return null

  const [, year, month, day] = match
  const boundary = new Date(Number(year), Number(month) - 1, Number(day))
  if (Number.isNaN(boundary.getTime())) return null
  if (endOfDay) boundary.setHours(23, 59, 59, 999)
  return boundary
}

function isWithinDateRange(record, dates) {
  if (!Array.isArray(dates) || dates.length !== 2 || (!dates[0] && !dates[1])) return true

  const createdAt = new Date(record?.createdAt)
  if (Number.isNaN(createdAt.getTime())) return false
  const start = localDateBoundary(dates[0])
  const end = localDateBoundary(dates[1], true)

  return (!start || createdAt >= start) && (!end || createdAt <= end)
}

function isToday(value, today) {
  const date = new Date(value)
  return !Number.isNaN(date.getTime()) &&
    date.getFullYear() === today.getFullYear() &&
    date.getMonth() === today.getMonth() &&
    date.getDate() === today.getDate()
}

function byMostRecent(first, second) {
  return new Date(second?.createdAt || 0).getTime() - new Date(first?.createdAt || 0).getTime()
}

export function filterRecords(records = [], filters = {}) {
  const normalizedFilters = normalizeRecordFilters(filters)
  const keyword = normalizedText(normalizedFilters.keyword).trim()
  const result = normalizedText(normalizedFilters.result || 'all')

  return records.filter((record) => {
    const matchesKeyword = !keyword ||
      normalizedText(record.patientName).includes(keyword) ||
      normalizedText(record.medicalNo).includes(keyword)
    const matchesResult = result === 'all' ||
      (result === 'abnormal' && isAbnormal(record)) ||
      (result === 'normal' && !isAbnormal(record))

    return matchesKeyword && matchesResult && isWithinDateRange(record, normalizedFilters.dates)
  })
}

export function deriveWorkbenchStats(records = [], patients = [], now = new Date()) {
  const today = now instanceof Date ? now : new Date(now)
  const abnormalRecords = records.filter(isAbnormal)
  const followUpReminders = patients
    .filter((patient) => patient?.followUpStatus === 'pending')
    .sort((first, second) => new Date(second?.updatedAt || 0).getTime() - new Date(first?.updatedAt || 0).getTime())
  const inferenceTimes = records
    .map((record) => Number(record?.inferenceTime))
    .filter(Number.isFinite)

  return {
    todayCount: records.filter((record) => isToday(record.createdAt, today)).length,
    abnormalRate: records.length === 0 ? 0 : (abnormalRecords.length / records.length) * 100,
    averageInferenceTime: inferenceTimes.length === 0
      ? 0
      : inferenceTimes.reduce((total, value) => total + value, 0) / inferenceTimes.length,
    pendingAbnormalReviews: followUpReminders.length,
    recentRecords: [...records].sort(byMostRecent).slice(0, 5),
    followUpReminders
  }
}

export function deriveDashboardStats(records = [], users = []) {
  const recordCount = records.length
  const abnormalCount = records.filter(isAbnormal).length

  return {
    recordCount,
    enabledUserCount: users.filter((user) => user.enabled === true).length,
    abnormalRate: recordCount === 0 ? 0 : (abnormalCount / recordCount) * 100
  }
}
