import { describe, expect, it } from 'vitest'
import { validatePasswordChange, validateProfile } from './profile'

describe('profile domain rules', () => {
  it('requires profile display name and department', () => {
    expect(validateProfile({ displayName: '', department: 'Gynecology' })).toMatchObject({ field: 'displayName' })
    expect(validateProfile({ displayName: 'Doctor', department: '' })).toMatchObject({ field: 'department' })
  })

  it('normalizes valid profile fields', () => {
    expect(validateProfile({ displayName: '  Doctor Li  ', department: '  Gynecology  ' })).toEqual({
      valid: true,
      value: { displayName: 'Doctor Li', department: 'Gynecology' }
    })
  })

  it('rejects invalid current demonstration password', () => {
    expect(validatePasswordChange({ currentPassword: 'bad', newPassword: '12345678', confirmPassword: '12345678' }, '123456').field).toBe('currentPassword')
  })

  it('rejects password confirmation mismatch', () => {
    expect(validatePasswordChange({ currentPassword: '123456', newPassword: '12345678', confirmPassword: 'different' }, '123456').field).toBe('confirmPassword')
  })

  it('rejects short and unchanged new passwords', () => {
    expect(validatePasswordChange({ currentPassword: '123456', newPassword: '1234567', confirmPassword: '1234567' }, '123456')).toMatchObject({ field: 'newPassword' })
    expect(validatePasswordChange({ currentPassword: '12345678', newPassword: '12345678', confirmPassword: '12345678' }, '12345678')).toMatchObject({ field: 'newPassword' })
  })

  it('accepts a valid local demonstration password change', () => {
    expect(validatePasswordChange({ currentPassword: '123456', newPassword: 'newpass123', confirmPassword: 'newpass123' }, '123456')).toEqual({
      valid: true,
      value: { newPassword: 'newpass123' }
    })
  })
})
