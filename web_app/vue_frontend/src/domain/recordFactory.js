import { formatPredictionLabel, toFiniteNumber } from './formatters'

function finite(value, fallback = 0) {
  return toFiniteNumber(value, fallback)
}

export function createScreeningRecord(result = {}, patient = {}, thumbnails = [], now = new Date().toISOString()) {
  const prediction = Number(result.prediction) === 1 ? 1 : 0
  const patientSnapshot = { ...patient }

  return {
    patientId: patient.id ?? null,
    patientName: String(patient.name ?? ''),
    medicalNo: String(patient.medicalNo ?? ''),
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
