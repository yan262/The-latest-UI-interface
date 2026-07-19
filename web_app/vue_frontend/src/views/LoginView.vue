<template>
  <section class="login-page">
    <div class="login-shell">
      <aside class="login-brand" aria-label="平台介绍">
        <img
          class="login-hero-image"
          :src="loginHeroImage"
          alt="阴道镜筛查设备"
        />
        <button class="back-button" type="button" aria-label="返回">
          <el-icon><ArrowLeft /></el-icon>
        </button>

        <div class="hero-copy">
          <h1>基于阴道镜图像的宫颈癌筛查系统</h1>
        </div>
      </aside>

      <main class="login-panel" aria-label="系统登录">
        <el-card class="login-card" shadow="never">
          <template #header>
            <div class="card-heading">
              <h2>系统登录</h2>
              <p>进入宫颈癌阴道镜 AI 筛查工作台</p>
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
              <el-link type="primary" underline="never">模型服务待连接</el-link>
            </div>
            <el-button class="login-button" type="primary" size="large" native-type="submit" :loading="isSubmitting" @click.prevent="submitLogin">
              {{ isSubmitting ? '正在登录' : '登录系统' }}
            </el-button>
          </el-form>

          <div class="demo-credentials">
            <strong>演示账号</strong>
            <div>
              <span>医护用户：doctor / 123456</span>
              <span>系统管理员：admin / 123456</span>
            </div>
          </div>
        </el-card>

        <p class="login-footnote">仅用于科研演示与本地联调，诊断结果需结合临床信息复核。</p>
      </main>
    </div>
  </section>
</template>

<script setup>
import { nextTick, reactive, ref } from 'vue'
import { ArrowLeft, Lock, User } from '@element-plus/icons-vue'
import { validateLogin } from '../domain/validators'
import loginHeroImage from '../assets/colposcope-login.png'

const props = defineProps({
  users: { type: Array, default: () => [] }
})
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

  const validation = validateLogin(form, captcha.value, props.users)
  if (!validation.valid) {
    validationErrors[validation.field] = validation.message
    await formRef.value.validateField(validation.field).catch(() => undefined)
    return
  }

  isSubmitting.value = true
  try {
    await nextTick()
    await new Promise((resolve) => requestAnimationFrame(resolve))
    emit('login', {
      username: form.username.trim(),
      userId: validation.user?.id ?? '',
      role: form.role,
      remember: form.remember
    })
  } finally {
    isSubmitting.value = false
  }
}
</script>

<style scoped>
.login-page {
  box-sizing: border-box;
  position: fixed;
  inset: 0;
  width: 100vw;
  height: 100vh;
  height: 100dvh;
  min-height: 100vh;
  min-height: 100dvh;
  background: linear-gradient(135deg, #10203c, #1f3f91);
  color: #17233d;
  display: block;
  padding: 24px;
  overflow: auto;
}

.login-shell {
  box-sizing: border-box;
  width: 100%;
  min-width: 0;
  min-height: calc(100vh - 48px);
  min-height: calc(100dvh - 48px);
  display: grid;
  grid-template-columns: minmax(0, 46fr) minmax(520px, 54fr);
  border-radius: 22px;
  background: #fff;
  box-shadow: 0 34px 90px rgba(3, 10, 28, .28);
  overflow: hidden;
}

.login-brand {
  position: relative;
  min-width: 0;
  padding: 42px;
  background: #183550;
  color: #fff;
  overflow: hidden;
}

.login-hero-image {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: 48% center;
}

.login-brand::before {
  content: "";
  position: absolute;
  inset: 0;
  background:
    linear-gradient(90deg, rgba(7, 27, 47, .16), transparent 58%),
    linear-gradient(0deg, rgba(5, 25, 45, .94) 0%, rgba(5, 25, 45, .62) 22%, transparent 58%);
  pointer-events: none;
  z-index: 1;
}

.login-brand::after {
  content: "";
  position: absolute;
  inset: auto 48px 38px 48px;
  height: 1px;
  background: linear-gradient(90deg, rgba(255, 255, 255, .65), transparent);
  z-index: 2;
}

.hero-copy {
  position: absolute;
  left: clamp(36px, 4vw, 56px);
  right: clamp(36px, 4vw, 56px);
  bottom: clamp(62px, 7vh, 86px);
  z-index: 3;
}

.back-button {
  width: 42px;
  height: 42px;
  border: 1px solid rgba(255, 255, 255, .26);
  border-radius: 999px;
  background: rgba(255, 255, 255, .18);
  color: #fff;
  cursor: pointer;
  display: grid;
  place-items: center;
  backdrop-filter: blur(10px);
  position: relative;
  z-index: 3;
}

.back-button:hover,
.back-button:focus-visible {
  outline: none;
  background: rgba(255, 255, 255, .25);
}

.hero-copy {
  max-width: 580px;
}

.hero-copy h1 {
  margin: 0;
  max-width: 560px;
  font-size: clamp(36px, 3.1vw, 54px);
  line-height: 1.14;
  letter-spacing: 0;
  text-shadow: 0 10px 28px rgba(0, 0, 0, .34);
  overflow-wrap: anywhere;
}

.login-panel {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  gap: 18px;
  padding: 48px clamp(42px, 5vw, 88px);
  background: #fff;
}

.login-card {
  border: 0;
  border-radius: 0;
  background: transparent;
  box-shadow: none;
  max-width: 620px;
  width: 100%;
}

.login-card :deep(.el-card__header) {
  padding: 0 0 26px;
  border-bottom: 0;
}

.login-card :deep(.el-card__body) {
  padding: 0;
}

.card-heading h2 {
  margin: 0 0 8px;
  color: #101828;
  font-size: 34px;
  line-height: 1.2;
  letter-spacing: 0;
}

.card-heading p {
  margin: 0;
  color: #6b7d90;
  font-size: 14px;
}

.login-card :deep(.el-form-item) {
  margin-bottom: 18px;
}

.login-card :deep(.el-form-item__label) {
  color: #344054;
  font-weight: 700;
}

.login-card :deep(.el-input__wrapper) {
  min-height: 46px;
  border-radius: 12px;
  background: #fff;
  box-shadow: 0 0 0 1px #d0d5dd inset;
}

.login-card :deep(.el-input__wrapper.is-focus) {
  box-shadow: 0 0 0 1px #2d8cf0 inset, 0 0 0 3px rgba(45, 140, 240, .12);
}

.captcha-row {
  width: 100%;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 118px;
  gap: 12px;
}

.captcha-box {
  border: 1px solid #d0d5dd;
  border-radius: 12px;
  background: #f8fafc;
  color: #123455;
  cursor: pointer;
  font-family: Consolas, "Courier New", monospace;
  font-size: 18px;
  font-weight: 900;
  letter-spacing: 2px;
}

.captcha-box:hover,
.captcha-box:focus-visible {
  border-color: #2d8cf0;
  outline: none;
  box-shadow: 0 0 0 3px rgba(45, 140, 240, .14);
}

.login-card :deep(.el-radio-group) {
  width: 100%;
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 10px;
}

.login-card :deep(.el-radio-button__inner) {
  width: 100%;
  border: 1px solid #d0d5dd;
  border-radius: 12px;
  box-shadow: none;
  padding: 12px 14px;
}

.login-card :deep(.el-radio-button:first-child .el-radio-button__inner),
.login-card :deep(.el-radio-button:last-child .el-radio-button__inner) {
  border-radius: 12px;
}

.login-options {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin: -2px 0 18px;
}

.login-button {
  width: 100%;
  min-height: 46px;
  border: 0;
  border-radius: 12px;
  background: #050505;
  font-weight: 800;
  box-shadow: 0 14px 24px rgba(16, 24, 40, .18);
}

.login-button:hover,
.login-button:focus {
  background: #1d1d1f;
}

.demo-credentials {
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 12px;
  margin-top: 18px;
  border: 1px solid #e4e7ec;
  border-radius: 12px;
  background: #f9fafb;
  padding: 13px;
  color: #5f7289;
  font-size: 12px;
}

.demo-credentials strong {
  color: #24364b;
}

.demo-credentials div {
  display: grid;
  gap: 4px;
}

.login-footnote {
  margin: 0;
  color: #7b8ca0;
  font-size: 12px;
  text-align: center;
}

:global(.dark) .login-page {
  background: linear-gradient(135deg, #0b1623, #111f2f 48%, #101a27);
}

:global(.dark) .login-shell,
:global(.dark) .login-card,
:global(.dark) .demo-credentials {
  border-color: #2a4056;
}

:global(.dark) .login-panel,
:global(.dark) .login-card,
:global(.dark) .demo-credentials {
  background: #142131;
}

:global(.dark) .card-heading h2,
:global(.dark) .demo-credentials strong {
  color: #f4f8fc;
}

:global(.dark) .card-heading p,
:global(.dark) .login-footnote,
:global(.dark) .demo-credentials {
  color: #9fb0c4;
}

@media (max-width: 980px) {
  .login-page {
    padding: 24px;
  }

  .login-shell {
    width: 100%;
    min-height: auto;
    grid-template-columns: 1fr;
  }

  .login-brand {
    min-height: 420px;
    padding: 32px;
  }

  .hero-copy {
    left: 32px;
    right: 32px;
    bottom: 58px;
  }

  .login-panel {
    padding: 32px;
  }
}

@media (max-width: 560px) {
  .login-page {
    padding: 0;
  }

  .login-shell {
    width: 100%;
    border: 0;
    border-radius: 0;
  }

  .login-brand,
  .login-panel {
    padding: 24px 18px;
  }

  .hero-copy h1 {
    font-size: 30px;
  }

  .hero-copy {
    left: 18px;
    right: 18px;
    bottom: 42px;
  }

  .login-card :deep(.el-radio-group),
  .demo-credentials {
    grid-template-columns: 1fr;
  }

  .captcha-row {
    grid-template-columns: 1fr;
  }

  .captcha-box {
    min-height: 42px;
  }

  .login-options {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
