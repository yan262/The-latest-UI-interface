import {
  ALLOWED_IMAGE_TYPES,
  DEMO_CREDENTIALS,
  MAX_IMAGE_COUNT,
  MAX_IMAGE_SIZE,
  PREDICTION_FORMAT_ERROR
} from './constants'
import { formatPredictionLabel, toFiniteNumber } from './formatters'

function error(field, message) {
  return { field, message }
}

function normalized(value) {
  return String(value ?? '').trim().toLocaleLowerCase()
}

function findLoginUser(username, role, users) {
  if (!Array.isArray(users)) return null
  return users.find((user) => normalized(user.username) === normalized(username) && user.role === role && user.enabled === true) ?? null
}

export function validateLogin(form = {}, captcha = '', users = null) {
  const username = String(form.username ?? '').trim()
  const password = String(form.password ?? '')
  const enteredCaptcha = String(form.captcha ?? '').trim()
  const role = form.role ?? 'doctor'

  if (!username) return error('username', '请输入用户名')
  if (!password) return error('password', '请输入密码')
  if (!enteredCaptcha) return error('captcha', '请输入验证码')
  if (!form.agree) return error('agree', '请先同意研究须知')
  if (Array.isArray(users) && users.some((user) => normalized(user.username) === normalized(username) && user.role !== role && user.enabled === true)) {
    return error('role', '选择的登录角色与账号不匹配')
  }
  const user = findLoginUser(username, role, users)
  const userPassword = String(user?.password ?? '123456')
  const expectedPassword = Array.isArray(users) ? (user ? userPassword : undefined) : DEMO_CREDENTIALS[username]
  if (expectedPassword !== password) return error('password', '账号或密码错误')
  if (enteredCaptcha.toLowerCase() !== String(captcha).trim().toLowerCase()) {
    return error('captcha', '验证码错误')
  }

  return user ? { valid: true, user } : { valid: true }
}

export function imageIdentity(file) {
  return `${file?.name ?? ''}:${file?.size ?? ''}:${file?.lastModified ?? ''}`
}

export function validateImageMeta(file, selected = []) {
  if (selected.length >= MAX_IMAGE_COUNT) {
    return { valid: false, code: 'limit', message: '最多选择四张图片' }
  }
  if (!file) {
    return { valid: false, code: 'required', message: '请选择图片' }
  }
  if (!ALLOWED_IMAGE_TYPES.includes(file.type)) {
    return { valid: false, code: 'type', message: '仅支持 JPEG 或 PNG 图片' }
  }
  if (!Number.isFinite(file.size) || file.size > MAX_IMAGE_SIZE) {
    return { valid: false, code: 'size', message: '图片大小不能超过 10 MB' }
  }

  const identity = imageIdentity(file)
  if (selected.some((item) => imageIdentity(item) === identity)) {
    return { valid: false, code: 'duplicate', message: '图片已选择' }
  }

  return { valid: true, code: 'ok', identity }
}

export function normalizePrediction(data = {}, imageCount = 0) {
  const normalProb = toFiniteNumber(data.normal_prob)
  const abnormalProb = toFiniteNumber(data.abnormal_prob)
  if (
    !Number.isFinite(normalProb) ||
    !Number.isFinite(abnormalProb) ||
    normalProb < 0 ||
    normalProb > 1 ||
    abnormalProb < 0 ||
    abnormalProb > 1
  ) {
    throw new Error(PREDICTION_FORMAT_ERROR)
  }

  const label = String(data.prediction_label ?? '').trim().toLowerCase()
  const rawPrediction = toFiniteNumber(data.prediction)
  const prediction = label === 'abnormal'
    ? 1
    : label === 'normal'
      ? 0
      : Number.isFinite(rawPrediction)
        ? Number(rawPrediction) === 1 ? 1 : 0
        : abnormalProb > normalProb ? 1 : 0

  const inferenceTime = toFiniteNumber(data.inference_time, 0)
  const normalizedImageCount = toFiniteNumber(imageCount, 0)

  return {
    prediction,
    predictionLabel: formatPredictionLabel(prediction),
    normalProb,
    abnormalProb,
    inferenceTime,
    imageCount: normalizedImageCount
  }
}
