import { describe, expect, it } from 'vitest'
import {
  deriveAdminStatistics,
  filterAuditLogs,
  filterUsers,
  validateAdminUserSave,
  validateModelSettings,
  validateUser
} from './admin'

describe('administrator domain rules', () => {
  const users = [
    { id: 'admin', username: 'Admin', displayName: 'System Admin', role: 'admin', department: 'Operations', enabled: true },
    { id: 'doctor', username: 'doctor.wang', displayName: 'Wang', role: 'doctor', department: 'Gynecology', enabled: false }
  ]

  const logs = [
    { id: 'one', timestamp: new Date(2026, 6, 17, 0, 0, 0).toISOString(), username: 'Admin', module: 'users', action: 'save-user', status: 'success', detail: 'Doctor Li' },
    { id: 'two', timestamp: new Date(2026, 6, 17, 23, 59, 59, 999).toISOString(), username: 'doctor.wang', module: 'model-settings', action: 'save-model-settings', status: 'failed', detail: 'Threshold' },
    { id: 'three', timestamp: new Date(2026, 6, 18, 0, 0, 0).toISOString(), username: 'Admin', module: 'session', action: 'login', status: 'success', detail: '' }
  ]

  it('requires a trimmed username before other user fields', () => {
    expect(validateUser({ username: '', displayName: '医生', role: 'doctor' })).toMatchObject({ field: 'username' })
  })

  it('rejects duplicate usernames without regard to case or whitespace', () => {
    expect(validateUser({ username: ' admin ', displayName: 'Another', role: 'admin', department: 'Operations', enabled: true }, users)).toMatchObject({ field: 'username' })
  })

  it('requires user display name, allowed role, department, and boolean enabled state', () => {
    expect(validateUser({ username: 'new', displayName: '', role: 'doctor', department: 'Gyn', enabled: true }, users)).toMatchObject({ field: 'displayName' })
    expect(validateUser({ username: 'new', displayName: 'New', role: 'nurse', department: 'Gyn', enabled: true }, users)).toMatchObject({ field: 'role' })
    expect(validateUser({ username: 'new', displayName: 'New', role: 'doctor', department: '', enabled: true }, users)).toMatchObject({ field: 'department' })
    expect(validateUser({ username: 'new', displayName: 'New', role: 'doctor', department: 'Gyn' }, users)).toMatchObject({ field: 'enabled' })
  })

  it('accepts a valid user while excluding its own id from uniqueness checks', () => {
    expect(validateUser({ id: 'admin', username: ' admin ', displayName: 'System Admin', role: 'admin', department: 'Operations', enabled: true }, users)).toEqual({ valid: true, value: expect.objectContaining({ username: 'admin' }) })
  })

  it('requires an initial password when creating a user', () => {
    expect(validateAdminUserSave({ username: 'new-doctor', displayName: 'New Doctor', role: 'doctor', department: 'Gynecology', enabled: true }, users)).toMatchObject({ field: 'password' })
    expect(validateAdminUserSave({ username: 'new-doctor', displayName: 'New Doctor', role: 'doctor', department: 'Gynecology', enabled: true, password: '12345', confirmPassword: '12345' }, users)).toMatchObject({ field: 'password' })
    expect(validateAdminUserSave({ username: 'new-doctor', displayName: 'New Doctor', role: 'doctor', department: 'Gynecology', enabled: true, password: 'doctor2026', confirmPassword: 'wrong2026' }, users)).toMatchObject({ field: 'confirmPassword' })
    expect(validateAdminUserSave({ username: 'new-doctor', displayName: 'New Doctor', role: 'doctor', department: 'Gynecology', enabled: true, password: 'doctor2026', confirmPassword: 'doctor2026' }, users)).toEqual({
      valid: true,
      value: expect.objectContaining({ username: 'new-doctor', password: 'doctor2026' })
    })
  })

  it('rejects saving the current administrator as disabled', () => {
    expect(validateAdminUserSave(
      { id: 'admin', username: 'Admin', displayName: 'System Admin', role: 'admin', department: 'Operations', enabled: false },
      users,
      { username: 'admin', role: 'admin' }
    )).toMatchObject({ field: 'enabled' })
  })

  it('rejects disabling the current administrator even when their username is edited', () => {
    expect(validateAdminUserSave(
      { id: 'admin', username: 'renamed-admin', displayName: 'System Admin', role: 'admin', department: 'Operations', enabled: false },
      users,
      { username: 'admin', role: 'admin' }
    )).toMatchObject({ field: 'enabled' })
  })

  it('rejects disabling the current administrator by stable session id after a rename', () => {
    const renamedUsers = [
      { id: 'admin', username: 'renamed-admin', displayName: 'System Admin', role: 'admin', department: 'Operations', enabled: true }
    ]

    expect(validateAdminUserSave(
      { id: 'admin', username: 'renamed-admin', displayName: 'System Admin', role: 'admin', department: 'Operations', enabled: false },
      renamedUsers,
      { userId: 'admin', username: 'admin', role: 'admin' }
    )).toMatchObject({ field: 'enabled' })
  })

  it('validates model settings threshold boundaries inclusively', () => {
    expect(validateModelSettings({ modelName: 'Swin-T', version: 'v2', abnormalThreshold: 1.2 }).field).toBe('abnormalThreshold')
    expect(validateModelSettings({ modelName: 'Swin-T', version: 'v2', abnormalThreshold: 0.1 })).toMatchObject({ valid: true })
    expect(validateModelSettings({ modelName: 'Swin-T', version: 'v2', abnormalThreshold: 0.9 })).toMatchObject({ valid: true })
  })

  it('rejects model settings when minimum images exceed maximum images', () => {
    expect(validateModelSettings({ modelName: 'Swin-T', version: 'v2', abnormalThreshold: 0.5, minimumImages: 4, maximumImages: 3 })).toMatchObject({ field: 'maximumImages' })
  })

  it('requires a model name and version', () => {
    expect(validateModelSettings({ modelName: '', version: 'v2', abnormalThreshold: 0.5 })).toMatchObject({ field: 'modelName' })
    expect(validateModelSettings({ modelName: 'Swin-T', version: '', abnormalThreshold: 0.5 })).toMatchObject({ field: 'version' })
  })

  it('filters users by case-insensitive keyword, role, and enabled status', () => {
    expect(filterUsers(users, { keyword: 'WANG', role: 'doctor', enabled: 'disabled' }).map((user) => user.id)).toEqual(['doctor'])
    expect(filterUsers(users, { keyword: '', role: 'all', enabled: 'enabled' }).map((user) => user.id)).toEqual(['admin'])
  })

  it('filters audit logs by keyword, module, status, and inclusive local dates', () => {
    expect(filterAuditLogs(logs, { keyword: 'doctor li', module: 'users', status: 'success', dates: ['2026-07-17', '2026-07-17'] }).map((log) => log.id)).toEqual(['one'])
    expect(filterAuditLogs(logs, { keyword: 'SESSION' }).map((log) => log.id)).toEqual(['three'])
    expect(filterAuditLogs(logs, { module: 'model-settings', status: 'failed', dates: ['2026-07-17', '2026-07-17'] }).map((log) => log.id)).toEqual(['two'])
    expect(filterAuditLogs(logs, { dates: ['2026-07-17', '2026-07-17'] }).map((log) => log.id)).toEqual(['one', 'two'])
  })

  it('derives stable empty administrator statistics', () => {
    expect(deriveAdminStatistics([], [], [], {}, null)).toEqual({
      totalScreenings: 0,
      totalUsers: 0,
      enabledUsers: 0,
      abnormalRate: 0,
      pendingPatients: 0,
      modelAvailable: false,
      recentActivity: [],
      roleDistribution: { admin: 0, doctor: 0 }
    })
  })

  it('derives dashboard model availability from actual health status', () => {
    expect(deriveAdminStatistics([], [], [], [], { modelName: 'Swin-T', version: 'v2' }, null).modelAvailable).toBe(false)
    expect(deriveAdminStatistics([], [], [], [], { modelName: 'Swin-T', version: 'v2' }, { status: 'ok' }).modelAvailable).toBe(true)
  })
})
