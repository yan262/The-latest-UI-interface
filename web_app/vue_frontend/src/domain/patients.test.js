import { describe, expect, it } from 'vitest'
import { filterPatients, normalizePatientFilters, validatePatient } from './patients'

describe('patient validation', () => {
  it('requires a patient name', () => {
    expect(validatePatient({ name: '', medicalNo: 'P1', age: 45 }).field).toBe('name')
  })

  it('rejects ages outside the inclusive adult range', () => {
    expect(validatePatient({ name: '张华', medicalNo: 'P1', age: 10 }).field).toBe('age')
    expect(validatePatient({ name: '张华', medicalNo: 'P1', age: 18 }).valid).toBe(true)
    expect(validatePatient({ name: '张华', medicalNo: 'P1', age: 100 }).valid).toBe(true)
    expect(validatePatient({ name: '张华', medicalNo: 'P1', age: 101 }).field).toBe('age')
  })

  it('trims entered text and requires an integer age and medical number', () => {
    const result = validatePatient({ name: ' 张华 ', medicalNo: ' P1 ', age: '45', phone: ' 13800000000 ', hpvTct: ' HPV+ ' })

    expect(result).toMatchObject({
      valid: true,
      value: { name: '张华', medicalNo: 'P1', age: 45, phone: '13800000000', hpvTct: 'HPV+' }
    })
    expect(validatePatient({ name: '张华', medicalNo: '', age: 45 }).field).toBe('medicalNo')
    expect(validatePatient({ name: '张华', medicalNo: 'P1', age: '45.5' }).field).toBe('age')
  })

  it('rejects duplicate medical numbers except for the edited patient', () => {
    const patients = [{ id: 'existing', medicalNo: 'P1' }]

    expect(validatePatient({ name: '李敏', medicalNo: ' p1 ', age: 45 }, { patients }).field).toBe('medicalNo')
    expect(validatePatient({ id: 'existing', name: '李敏', medicalNo: ' p1 ', age: 45 }, { patients }).valid).toBe(true)
  })

  it('accepts only known follow-up statuses', () => {
    expect(validatePatient({ name: '张华', medicalNo: 'P1', age: 45, followUpStatus: 'scheduled' }).valid).toBe(true)
    expect(validatePatient({ name: '张华', medicalNo: 'P1', age: 45, followUpStatus: 'overdue' }).field).toBe('followUpStatus')
  })
})

describe('patient filtering', () => {
  const patients = [
    { id: 'one', name: '张华', medicalNo: 'P1', followUpStatus: 'pending' },
    { id: 'two', name: 'Li Min', medicalNo: 'Case-02', followUpStatus: 'scheduled' },
    { id: 'three', name: '王燕', medicalNo: 'P3', followUpStatus: 'completed' }
  ]

  it('combines case-insensitive keyword and status filters', () => {
    expect(filterPatients(patients, { keyword: 'P1', status: 'pending' })).toHaveLength(1)
    expect(filterPatients(patients, { keyword: 'case', status: 'scheduled' }).map((patient) => patient.id)).toEqual(['two'])
    expect(filterPatients(patients, { keyword: '张', status: 'all' }).map((patient) => patient.id)).toEqual(['one'])
  })

  it('keeps every status when the all-status filter is selected', () => {
    expect(filterPatients(patients, normalizePatientFilters({ keyword: '', status: 'all' }))).toEqual(patients)
  })
})
