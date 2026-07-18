function trim(value) {
  return String(value ?? '').trim()
}

function error(field, message) {
  return { valid: false, field, message }
}

export function validateProfile(input = {}) {
  const value = {
    displayName: trim(input.displayName),
    department: trim(input.department)
  }

  if (!value.displayName) return error('displayName', '请输入显示名称')
  if (!value.department) return error('department', '请输入所属科室')

  return { valid: true, value }
}

export function validatePasswordChange(input = {}, currentDemoPassword = '123456') {
  const currentPassword = String(input.currentPassword ?? '')
  const newPassword = String(input.newPassword ?? '')
  const confirmPassword = String(input.confirmPassword ?? '')

  if (currentPassword !== currentDemoPassword) return error('currentPassword', '当前演示密码不正确')
  if (newPassword.length < 8) return error('newPassword', '新密码至少 8 位')
  if (newPassword === currentPassword) return error('newPassword', '新密码不能与当前密码相同')
  if (newPassword !== confirmPassword) return error('confirmPassword', '两次输入的新密码不一致')

  return { valid: true, value: { newPassword } }
}
