import { describe, expect, it } from 'vitest'
import { validateLogin, validateImageMeta, normalizePrediction } from './validators'
import { filterRecords, deriveDashboardStats } from './statistics'

describe('domain behavior', () => {
  it('rejects an invalid demonstration login', () => {
    expect(validateLogin({ username: 'doctor', password: 'bad', captcha: '8A5K', agree: true }, '8A5K')).toEqual({ field: 'password', message: '账号或密码错误' })
  })

  it('rejects duplicate images and a fifth image', () => {
    const selected = [{ name: 'a.jpg', size: 100, lastModified: 1 }]
    expect(validateImageMeta({ name: 'a.jpg', type: 'image/jpeg', size: 100, lastModified: 1 }, selected).code).toBe('duplicate')
    expect(validateImageMeta({ name: 'e.jpg', type: 'image/jpeg', size: 100, lastModified: 5 }, Array(4).fill(selected[0])).code).toBe('limit')
  })

  it('normalizes and validates prediction probabilities', () => {
    expect(normalizePrediction({ prediction_label: 'Abnormal', normal_prob: 0.2, abnormal_prob: 0.8, inference_time: 1 }, 4).prediction).toBe(1)
    expect(() => normalizePrediction({ normal_prob: 2, abnormal_prob: -1 }, 3)).toThrow('预测概率格式异常')
  })

  it('filters by keyword and result', () => {
    const rows = [{ patientName: '张华', medicalNo: 'P1', prediction: 1 }, { patientName: '李敏', medicalNo: 'P2', prediction: 0 }]
    expect(filterRecords(rows, { keyword: 'P1', result: 'abnormal' })).toHaveLength(1)
  })

  it('derives record statistics', () => {
    expect(deriveDashboardStats([{ prediction: 1 }, { prediction: 0 }], [{ enabled: true }]).abnormalRate).toBe(50)
  })

  it('accepts both demonstration accounts and ignores captcha case', () => {
    expect(validateLogin({ username: 'doctor', password: '123456', captcha: '8a5k', agree: true }, '8A5K')).toEqual({ valid: true })
    expect(validateLogin({ username: 'admin', password: '123456', captcha: '8A5K', agree: true }, '8A5K')).toEqual({ valid: true })
  })

  it('accepts renamed enabled users from the user directory', () => {
    const users = [{ id: 'user-admin', username: 'renamed-admin', role: 'admin', enabled: true }]

    expect(validateLogin({ username: 'renamed-admin', password: '123456', captcha: '8A5K', role: 'admin', agree: true }, '8A5K', users)).toEqual({
      valid: true,
      user: users[0]
    })
  })

  it('uses the saved password for enabled users from the user directory', () => {
    const users = [{ id: 'user-doctor-new', username: 'doctor-li', role: 'doctor', enabled: true, password: 'li2026pwd' }]

    expect(validateLogin({ username: 'doctor-li', password: 'li2026pwd', captcha: '8A5K', role: 'doctor', agree: true }, '8A5K', users)).toEqual({
      valid: true,
      user: users[0]
    })
    expect(validateLogin({ username: 'doctor-li', password: '123456', captcha: '8A5K', role: 'doctor', agree: true }, '8A5K', users)).toEqual({
      field: 'password',
      message: '账号或密码错误'
    })
  })

  it('rejects disabled users from the user directory', () => {
    const users = [{ id: 'user-admin', username: 'admin', role: 'admin', enabled: false }]

    expect(validateLogin({ username: 'admin', password: '123456', captcha: '8A5K', role: 'admin', agree: true }, '8A5K', users)).toEqual({
      field: 'password',
      message: '账号或密码错误'
    })
  })

  it('returns field errors for required login values and research notice', () => {
    expect(validateLogin({}, '8A5K')).toEqual({ field: 'username', message: '请输入用户名' })
    expect(validateLogin({ username: 'doctor', password: '123456', captcha: '8A5K', agree: false }, '8A5K').field).toBe('agree')
    expect(validateLogin({ username: 'doctor', password: '123456', captcha: 'bad', agree: true }, '8A5K').field).toBe('captcha')
  })

  it('rejects unsupported and oversized image metadata', () => {
    expect(validateImageMeta({ name: 'a.gif', type: 'image/gif', size: 100, lastModified: 1 }, []).code).toBe('type')
    expect(validateImageMeta({ name: 'a.jpg', type: 'image/jpeg', size: 10 * 1024 * 1024 + 1, lastModified: 1 }, []).code).toBe('size')
  })

  it('returns camelCase prediction fields after numeric coercion', () => {
    expect(normalizePrediction({ prediction_label: 'Normal', normal_prob: '0.75', abnormal_prob: '0.25', inference_time: '1.5' }, '3')).toEqual({
      prediction: 0,
      predictionLabel: 'Normal',
      normalProb: 0.75,
      abnormalProb: 0.25,
      inferenceTime: 1.5,
      imageCount: 3
    })
  })

  it('matches patient names and medical numbers without case sensitivity', () => {
    const rows = [{ patientName: 'Zhang Hua', medicalNo: 'P1', prediction: 1 }, { patientName: 'Li Min', medicalNo: 'P2', prediction: 0 }]
    expect(filterRecords(rows, { keyword: 'zhang', result: 'all' })).toEqual([rows[0]])
    expect(filterRecords(rows, { keyword: 'p', result: 'normal' })).toEqual([rows[1]])
  })

  it('keeps empty dashboard statistics finite', () => {
    expect(deriveDashboardStats([], [])).toEqual({ recordCount: 0, enabledUserCount: 0, abnormalRate: 0 })
  })
})
