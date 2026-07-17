import { describe, expect, it } from 'vitest'
import { deriveWorkbenchStats, filterRecords, normalizeRecordFilters } from './statistics'

describe('screening record statistics', () => {
  it('filters records by inclusive local date range and keyword', () => {
    const rows = [{ patientName: '张华', medicalNo: 'P1', prediction: 1, createdAt: '2026-07-17T08:00:00.000Z' }]

    expect(filterRecords(rows, { keyword: '张', result: 'all', dates: ['2026-07-17', '2026-07-17'] })).toHaveLength(1)
  })

  it('includes records at the end of the selected local day', () => {
    const rows = [{ patientName: '李敏', medicalNo: 'P2', prediction: 0, createdAt: '2026-07-17T15:59:59.999Z' }]

    expect(filterRecords(rows, { dates: ['2026-07-17', '2026-07-17'] })).toEqual(rows)
  })

  it('rejects records outside a selected date range while retaining empty filters', () => {
    const rows = [
      { patientName: '张华', medicalNo: 'P1', prediction: 1, createdAt: '2026-07-16T08:00:00.000Z' },
      { patientName: '李敏', medicalNo: 'P2', prediction: 0, createdAt: '2026-07-18T08:00:00.000Z' }
    ]

    expect(filterRecords(rows, { dates: ['2026-07-17', '2026-07-17'] })).toEqual([])
    expect(filterRecords(rows, {})).toEqual(rows)
  })

  it('includes exact local start and end instants and rejects adjacent instants', () => {
    const rows = [
      { id: 'before', createdAt: new Date(2026, 6, 16, 23, 59, 59, 999).toISOString() },
      { id: 'start', createdAt: new Date(2026, 6, 17, 0, 0, 0, 0).toISOString() },
      { id: 'end', createdAt: new Date(2026, 6, 17, 23, 59, 59, 999).toISOString() },
      { id: 'after', createdAt: new Date(2026, 6, 18, 0, 0, 0, 0).toISOString() }
    ]

    expect(filterRecords(rows, { dates: ['2026-07-17', '2026-07-17'] }).map((row) => row.id)).toEqual(['start', 'end'])
  })

  it('combines keyword, result, and date filters while rejecting out-of-range rows', () => {
    const rows = [
      { id: 'match', patientName: 'Zhang Hua', medicalNo: 'P1', prediction: 1, createdAt: new Date(2026, 6, 17, 12).toISOString() },
      { id: 'normal', patientName: 'Zhang Hua', medicalNo: 'P2', prediction: 0, createdAt: new Date(2026, 6, 17, 12).toISOString() },
      { id: 'other', patientName: 'Li Min', medicalNo: 'P3', prediction: 1, createdAt: new Date(2026, 6, 17, 12).toISOString() },
      { id: 'outside', patientName: 'Zhang Hua', medicalNo: 'P4', prediction: 1, createdAt: new Date(2026, 6, 18, 12).toISOString() }
    ]

    expect(filterRecords(rows, {
      keyword: 'ZHANG',
      result: 'abnormal',
      dates: ['2026-07-17', '2026-07-17']
    }).map((row) => row.id)).toEqual(['match'])
  })

  it('normalizes a cleared null date range without filtering records', () => {
    const rows = [{ patientName: '张华', medicalNo: 'P1', prediction: 1, createdAt: '2026-07-17T08:00:00.000Z' }]
    const filters = normalizeRecordFilters({ dates: null })

    expect(filters.dates).toEqual([])
    expect(filterRecords(rows, filters)).toEqual(rows)
  })

  it('derives average inference time and stable empty workbench statistics', () => {
    const today = new Date()
    const rows = [
      { prediction: 1, inferenceTime: 0.8, createdAt: today.toISOString() },
      { prediction: 0, inferenceTime: 1.2, createdAt: today.toISOString() }
    ]

    expect(deriveWorkbenchStats(rows, [{ id: 'pending', followUpStatus: 'pending' }])).toMatchObject({
      todayCount: 2,
      abnormalRate: 50,
      averageInferenceTime: 1,
      pendingAbnormalReviews: 1
    })
    expect(deriveWorkbenchStats([], [])).toMatchObject({
      todayCount: 0,
      abnormalRate: 0,
      averageInferenceTime: 0,
      pendingAbnormalReviews: 0,
      recentRecords: [],
      followUpReminders: []
    })
  })

  it('counts pending reviews from patient follow-up state rather than abnormal history', () => {
    const records = [{ prediction: 1 }, { prediction: 1 }, { prediction: 0 }]
    const patients = [
      { id: 'pending', followUpStatus: 'pending' },
      { id: 'completed', followUpStatus: 'completed' }
    ]

    expect(deriveWorkbenchStats(records, patients).pendingAbnormalReviews).toBe(1)
    expect(deriveWorkbenchStats(records, []).pendingAbnormalReviews).toBe(0)
  })
})
