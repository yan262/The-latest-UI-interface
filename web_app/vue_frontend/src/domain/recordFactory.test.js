import { describe, expect, it } from 'vitest'
import {
  createDiagnosisRequestFingerprint,
  createScreeningRecord,
  hasDiagnosisContextChanged,
  isDiagnosisRequestCurrent
} from './recordFactory'

describe('createScreeningRecord', () => {
  it('creates a diagnosis-time patient snapshot', () => {
    const record = createScreeningRecord(
      { prediction: 1, normalProb: 0.1, abnormalProb: 0.9, inferenceTime: 0.8, imageCount: 3 },
      { id: 'p1', name: '张华', medicalNo: 'P001' },
      ['thumb'],
      '2026-07-17T08:00:00.000Z'
    )

    expect(record).toMatchObject({
      patientId: 'p1',
      patientName: '张华',
      medicalNo: 'P001',
      predictionLabel: 'Abnormal',
      thumbnails: ['thumb']
    })
    expect(record.patientSnapshot).toEqual({ id: 'p1', name: '张华', medicalNo: 'P001' })
  })

  it('labels a normal diagnosis', () => {
    const record = createScreeningRecord({ prediction: 0 }, { name: '李敏', medicalNo: 'P002' }, [])

    expect(record.predictionLabel).toBe('Normal')
    expect(record.prediction).toBe(0)
  })

  it('clones thumbnail arrays', () => {
    const thumbnails = ['first']
    const record = createScreeningRecord({}, {}, thumbnails)
    thumbnails.push('second')

    expect(record.thumbnails).toEqual(['first'])
  })

  it('uses the supplied diagnosis timestamp', () => {
    const record = createScreeningRecord({}, {}, [], '2026-07-17T08:00:00.000Z')

    expect(record.createdAt).toBe('2026-07-17T08:00:00.000Z')
  })

  it('supports patients without an assigned id', () => {
    const record = createScreeningRecord({}, { name: '未建档患者', medicalNo: 'P003' }, [])

    expect(record.patientId).toBeNull()
  })

  it('captures all exportable patient fields at diagnosis time', () => {
    const record = createScreeningRecord(
      { prediction: 0 },
      { name: '李敏', medicalNo: 'P004', age: 42, examDate: '2026-07-17', hpvTct: 'HPV negative' },
      [],
      '2026-07-17T09:00:00.000Z'
    )

    expect(record).toMatchObject({
      patientName: '李敏',
      medicalNo: 'P004',
      age: 42,
      examDate: '2026-07-17',
      hpvTct: 'HPV negative',
      createdAt: '2026-07-17T09:00:00.000Z'
    })
  })

  it('detects changes to every diagnosis-context field', () => {
    const snapshot = {
      name: '张华',
      medicalNo: 'P001',
      age: 40,
      examDate: '2026-07-17',
      hpvTct: 'HPV positive'
    }

    expect(hasDiagnosisContextChanged(snapshot, { ...snapshot })).toBe(false)
    for (const field of ['name', 'medicalNo', 'age', 'examDate', 'hpvTct']) {
      expect(hasDiagnosisContextChanged(snapshot, { ...snapshot, [field]: `${snapshot[field]} changed` }), field).toBe(true)
    }
  })

  it('ignores patient fields outside the diagnosis context', () => {
    const snapshot = { name: '张华', medicalNo: 'P001', age: 40, examDate: '', hpvTct: '' }

    expect(hasDiagnosisContextChanged(snapshot, { ...snapshot, phone: '13800000000' })).toBe(false)
  })

  it('fingerprints the captured patient context, file identities, and image count', () => {
    const context = { name: ' 张华 ', medicalNo: 'P001', age: '40', examDate: '2026-07-17', hpvTct: '' }
    const files = [
      { name: 'a.jpg', type: 'image/jpeg', size: 100, lastModified: 1 },
      { name: 'b.png', type: 'image/png', size: 200, lastModified: 2 }
    ]

    const fingerprint = createDiagnosisRequestFingerprint(context, files)

    expect(fingerprint).toBe(createDiagnosisRequestFingerprint({ ...context, name: '张华', age: 40 }, files))
    expect(fingerprint).not.toBe(createDiagnosisRequestFingerprint({ ...context, medicalNo: 'P002' }, files))
    expect(fingerprint).not.toBe(createDiagnosisRequestFingerprint(context, files.slice(0, 1)))
    expect(fingerprint).not.toBe(createDiagnosisRequestFingerprint(context, [{ ...files[0], size: 101 }, files[1]]))
  })

  it('rejects requests when either context version or fingerprint is stale', () => {
    const request = { version: 3, fingerprint: 'captured' }

    expect(isDiagnosisRequestCurrent(request, 3, 'captured')).toBe(true)
    expect(isDiagnosisRequestCurrent(request, 4, 'captured')).toBe(false)
    expect(isDiagnosisRequestCurrent(request, 3, 'changed')).toBe(false)
  })
})
