function normalizedText(value) {
  return String(value ?? '').toLocaleLowerCase()
}

function isAbnormal(record) {
  return Number(record?.prediction) === 1 || normalizedText(record?.predictionLabel) === 'abnormal'
}

export function filterRecords(records = [], filters = {}) {
  const keyword = normalizedText(filters.keyword).trim()
  const result = normalizedText(filters.result || 'all')

  return records.filter((record) => {
    const matchesKeyword = !keyword ||
      normalizedText(record.patientName).includes(keyword) ||
      normalizedText(record.medicalNo).includes(keyword)
    const matchesResult = result === 'all' ||
      (result === 'abnormal' && isAbnormal(record)) ||
      (result === 'normal' && !isAbnormal(record))

    return matchesKeyword && matchesResult
  })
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
