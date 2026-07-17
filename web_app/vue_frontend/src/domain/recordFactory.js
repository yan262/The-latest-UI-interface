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

export function createDiagnosisRequestFingerprint(context = {}, files = []) {
  const patient = Object.fromEntries(
    DIAGNOSIS_CONTEXT_FIELDS.map((field) => [field, contextValue(field, context[field])])
  )
  const images = Array.from(files, (file) => ({
    name: String(file?.name ?? ''),
    type: String(file?.type ?? ''),
    size: Number(file?.size ?? 0),
    lastModified: Number(file?.lastModified ?? 0)
  }))

  return JSON.stringify({ patient, images, imageCount: images.length })
}

export function isDiagnosisRequestCurrent(request = {}, currentVersion, currentFingerprint) {
  return request.version === currentVersion && request.fingerprint === currentFingerprint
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
