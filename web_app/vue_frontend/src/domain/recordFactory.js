import { formatPredictionLabel, toFiniteNumber } from './formatters'

export const DIAGNOSIS_CONTEXT_FIELDS = Object.freeze(['name', 'medicalNo', 'age', 'examDate', 'hpvTct'])

function finite(value, fallback = 0) {
  return toFiniteNumber(value, fallback)
}

function contextValue(field, value) {
  if (field !== 'age') return String(value ?? '').trim()
  if (value === null || value === undefined || value === '') return null
  const number = Number(value)
  return Number.isFinite(number) ? number : String(value).trim()
}

export function hasDiagnosisContextChanged(snapshot = {}, current = {}) {
  return DIAGNOSIS_CONTEXT_FIELDS.some((field) => (
    contextValue(field, snapshot[field]) !== contextValue(field, current[field])
  ))
}

export function createScreeningRecord(result = {}, patient = {}, thumbnails = [], now = new Date().toISOString()) {
  const prediction = Number(result.prediction) === 1 ? 1 : 0
  const patientSnapshot = { ...patient }

  return {
    patientId: patient.id ?? null,
    patientName: String(patient.name ?? ''),
    medicalNo: String(patient.medicalNo ?? ''),
    age: finite(patient.age, null),
    examDate: String(patient.examDate ?? ''),
    hpvTct: String(patient.hpvTct ?? ''),
    patientSnapshot,
    prediction,
    predictionLabel: formatPredictionLabel(prediction),
    normalProb: finite(result.normalProb ?? result.normal_prob),
    abnormalProb: finite(result.abnormalProb ?? result.abnormal_prob),
    inferenceTime: finite(result.inferenceTime ?? result.inference_time),
    imageCount: finite(result.imageCount ?? result.image_count),
    thumbnails: [...thumbnails],
    createdAt: now
  }
}
