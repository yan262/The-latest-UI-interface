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

    expect(deriveWorkbenchStats(rows, [])).toMatchObject({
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
})
