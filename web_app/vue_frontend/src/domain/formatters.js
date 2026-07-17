export function toFiniteNumber(value, fallback = Number.NaN) {
  if (value === null || value === undefined || (typeof value === 'string' && value.trim() === '')) {
    return fallback
  }

  const number = Number(value)
  return Number.isFinite(number) ? number : fallback
}

export function formatPredictionLabel(prediction) {
  return Number(prediction) === 1 ? 'Abnormal' : 'Normal'
}
