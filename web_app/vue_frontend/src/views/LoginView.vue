<template>
  <section class="login-page">
    <div class="login-brand">
      <div class="brand-mark">AI</div>
      <h1>阴道镜宫颈癌 AI 辅助筛查系统</h1>
      <p>Swin-Transformer 多图融合，面向医护工作台与系统管理的科研演示平台。</p>
    </div>

    <div class="login-panel">
      <el-card class="login-card" shadow="never">
        <template #header>
          <div>
            <h2>系统登录</h2>
            <p>请选择角色并使用演示账号进入对应工作台。</p>
          </div>
        </template>

        <el-form ref="formRef" :model="form" :rules="rules" label-position="top" @submit.prevent="submitLogin">
          <el-form-item label="账号" prop="username">
            <el-input v-model="form.username" :prefix-icon="User" autocomplete="username" placeholder="doctor / admin" @input="clearIdentityErrors" />
          </el-form-item>
          <el-form-item label="密码" prop="password">
            <el-input v-model="form.password" :prefix-icon="Lock" autocomplete="current-password" placeholder="请输入密码" show-password @input="clearFieldError('password')" />
          </el-form-item>
          <el-form-item label="图形验证码" prop="captcha">
            <div class="captcha-row">
              <el-input v-model="form.captcha" placeholder="输入右侧验证码" @input="clearFieldError('captcha')" />
              <el-tooltip content="更换验证码" placement="top">
                <button class="captcha-box" type="button" aria-label="更换验证码" @click="refreshCaptcha">{{ captcha }}</button>
              </el-tooltip>
            </div>
          </el-form-item>
          <el-form-item label="登录角色" prop="role">
            <el-radio-group v-model="form.role" @change="clearIdentityErrors">
              <el-radio-button value="doctor">医护用户</el-radio-button>
              <el-radio-button value="admin">系统管理员</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item prop="agree">
            <el-checkbox v-model="form.agree" @change="clearFieldError('agree')">我已阅读并同意科研演示使用说明</el-checkbox>
          </el-form-item>
          <div class="login-options">
            <el-checkbox v-model="form.remember">记住登录状态</el-checkbox>
            <el-link type="primary" underline="never">科研演示环境</el-link>
          </div>
          <el-button class="login-button" type="primary" size="large" native-type="submit" :loading="isSubmitting" @click.prevent="submitLogin">
            {{ isSubmitting ? '正在登录' : '登录系统' }}
          </el-button>
        </el-form>

        <div class="demo-credentials">
          <strong>演示账号</strong>
          <span>医护用户：doctor / 123456</span><br>
          <span>系统管理员：admin / 123456</span>
        </div>
      </el-card>
    </div>
  </section>
</template>

<script setup>
import { nextTick, reactive, ref } from 'vue'
import { Lock, User } from '@element-plus/icons-vue'
import { validateLogin } from '../domain/validators'

const emit = defineEmits(['login'])
const formRef = ref()
const captcha = ref(createCaptcha())
const isSubmitting = ref(false)
const validationErrors = reactive({})
const form = reactive({
  username: 'doctor',
  password: '',
  captcha: '',
  role: 'doctor',
  agree: false,
  remember: false
})

const rules = {
  username: [{ validator: createRule('username', '请输入用户名'), trigger: 'blur' }],
  password: [{ validator: createRule('password', '请输入密码'), trigger: 'blur' }],
  captcha: [{ validator: createRule('captcha', '请输入验证码'), trigger: 'blur' }],
  role: [{ validator: createRule('role', '请选择登录角色'), trigger: 'change' }],
  agree: [{ validator: createRule('agree', '请先同意科研演示使用说明'), trigger: 'change' }]
}

function createCaptcha() {
  const characters = '23456789ABCDEFGHJKLMNPQRSTUVWXYZ'
  return Array.from({ length: 4 }, () => characters[Math.floor(Math.random() * characters.length)]).join('')
}

function createRule(field, requiredMessage) {
  return (_rule, value, callback) => {
    if (validationErrors[field]) return callback(new Error(validationErrors[field]))
    if (field === 'agree' && !value) return callback(new Error(requiredMessage))
    if (field !== 'agree' && !String(value ?? '').trim()) return callback(new Error(requiredMessage))
    callback()
  }
}

function clearFieldError(field) {
  delete validationErrors[field]
}

function clearIdentityErrors() {
  clearFieldError('username')
  clearFieldError('password')
  clearFieldError('role')
}

function refreshCaptcha() {
  captcha.value = createCaptcha()
  form.captcha = ''
  clearFieldError('captcha')
  formRef.value?.clearValidate('captcha')
}

async function submitLogin() {
  if (isSubmitting.value) return

  try {
    await formRef.value.validate()
  } catch {
    return
  }

  const validation = validateLogin(form, captcha.value)
  if (!validation.valid) {
    validationErrors[validation.field] = validation.message
    await formRef.value.validateField(validation.field).catch(() => undefined)
    return
  }

  if (form.role !== form.username.trim()) {
    validationErrors.role = '选择的登录角色与账号不匹配'
    await formRef.value.validateField('role').catch(() => undefined)
    return
  }

  isSubmitting.value = true
  try {
    await nextTick()
    await new Promise((resolve) => requestAnimationFrame(resolve))
    emit('login', {
      username: form.username.trim(),
      role: form.role,
      remember: form.remember
    })
  } finally {
    isSubmitting.value = false
  }
}
</script>
