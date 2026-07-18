<template>
  <div class="profile-view">
    <section class="profile-heading">
      <div>
        <p>个人中心</p>
        <h2>账户与偏好</h2>
      </div>
      <el-tag :type="session.authenticated ? 'success' : 'info'" effect="light">{{ session.authenticated ? '账号启用' : '未登录' }}</el-tag>
    </section>

    <section class="profile-grid">
      <article class="profile-card account-card">
        <header>
          <div class="avatar-mark">{{ avatarText }}</div>
          <div>
            <h3>{{ profile?.displayName || session.username || '-' }}</h3>
            <span>{{ roleLabel(session.role) }}</span>
          </div>
        </header>
        <dl>
          <div><dt>登录账号</dt><dd>{{ session.username || '-' }}</dd></div>
          <div><dt>用户角色</dt><dd>{{ roleLabel(session.role) }}</dd></div>
          <div><dt>所属科室</dt><dd>{{ profile?.department || '-' }}</dd></div>
          <div><dt>账号状态</dt><dd>{{ session.authenticated ? '启用' : '未登录' }}</dd></div>
        </dl>
      </article>

      <article class="profile-card">
        <header class="card-heading"><h3>资料维护</h3><span>本地演示数据</span></header>
        <el-form label-position="top" :model="profileForm" @submit.prevent="saveProfileForm">
          <el-form-item label="显示名称" :error="errorFor(profileErrors, 'displayName')">
            <el-input v-model="profileForm.displayName" maxlength="40" autocomplete="off" />
          </el-form-item>
          <el-form-item label="所属科室" :error="errorFor(profileErrors, 'department')">
            <el-input v-model="profileForm.department" maxlength="40" autocomplete="off" />
          </el-form-item>
          <div class="form-actions">
            <el-button :icon="RefreshLeft" @click="resetProfileForm">恢复</el-button>
            <el-button type="primary" :icon="Check" @click="saveProfileForm">保存资料</el-button>
          </div>
        </el-form>
      </article>

      <article class="profile-card">
        <header class="card-heading"><h3>演示密码</h3><span>仅用于本地页面反馈</span></header>
        <el-alert title="此处不会修改后端认证，仅模拟科研演示环境的密码更新反馈。" type="info" :closable="false" show-icon />
        <el-form label-position="top" :model="passwordForm" @submit.prevent="changePassword">
          <el-form-item label="当前演示密码" :error="errorFor(passwordErrors, 'currentPassword')">
            <el-input v-model="passwordForm.currentPassword" show-password autocomplete="current-password" />
          </el-form-item>
          <el-form-item label="新密码" :error="errorFor(passwordErrors, 'newPassword')">
            <el-input v-model="passwordForm.newPassword" show-password autocomplete="new-password" />
          </el-form-item>
          <el-form-item label="确认新密码" :error="errorFor(passwordErrors, 'confirmPassword')">
            <el-input v-model="passwordForm.confirmPassword" show-password autocomplete="new-password" />
          </el-form-item>
          <div class="form-actions">
            <el-button :icon="RefreshLeft" @click="resetPasswordForm">清空</el-button>
            <el-button type="primary" :icon="Lock" @click="changePassword">更新演示密码</el-button>
          </div>
        </el-form>
      </article>

      <article class="profile-card preference-card">
        <header class="card-heading"><h3>界面偏好</h3><span>同步顶部主题开关</span></header>
        <div class="theme-row">
          <span>{{ isDark ? '深色模式' : '浅色模式' }}</span>
          <el-switch :model-value="isDark" active-text="深色" inactive-text="浅色" aria-label="切换深色模式" @change="$emit('toggle-theme')" />
        </div>
        <p>主题偏好会保存在浏览器本地，便于论文演示时快速切换环境光线。</p>
      </article>
    </section>
  </div>
</template>

<script setup>
import { computed, reactive, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Check, Lock, RefreshLeft } from '@element-plus/icons-vue'
import { validatePasswordChange, validateProfile } from '../domain/profile'

const props = defineProps({
  session: { type: Object, default: () => ({}) },
  profile: { type: Object, default: null },
  isDark: Boolean,
  saveProfile: { type: Function, required: true }
})
defineEmits(['toggle-theme'])

const profileForm = reactive({ displayName: '', department: '' })
const passwordForm = reactive({ currentPassword: '', newPassword: '', confirmPassword: '' })
const profileErrors = reactive({})
const passwordErrors = reactive({})

const avatarText = computed(() => (props.profile?.displayName || props.session.username || 'U').slice(0, 1).toUpperCase())

watch(() => props.profile, resetProfileForm, { immediate: true, deep: true })

function clearErrors(target) {
  Object.keys(target).forEach((key) => delete target[key])
}

function errorFor(errors, field) {
  return errors[field] ?? ''
}

function roleLabel(role) {
  return role === 'admin' ? '系统管理员' : '医护用户'
}

function resetProfileForm() {
  Object.assign(profileForm, {
    displayName: props.profile?.displayName ?? '',
    department: props.profile?.department ?? ''
  })
  clearErrors(profileErrors)
}

function saveProfileForm() {
  const result = validateProfile(profileForm)
  clearErrors(profileErrors)
  if (!result.valid) {
    profileErrors[result.field] = result.message
    return
  }

  try {
    props.saveProfile(result.value)
    ElMessage.success('个人资料已保存')
  } catch (error) {
    ElMessage.error(error.message || '保存个人资料失败')
  }
}

function resetPasswordForm() {
  Object.assign(passwordForm, { currentPassword: '', newPassword: '', confirmPassword: '' })
  clearErrors(passwordErrors)
}

function changePassword() {
  const result = validatePasswordChange(passwordForm, '123456')
  clearErrors(passwordErrors)
  if (!result.valid) {
    passwordErrors[result.field] = result.message
    return
  }

  resetPasswordForm()
  ElMessage.success('演示密码已更新。本地页面仅展示反馈，不影响后端认证。')
}
</script>

<style scoped>
.profile-view { width: 100%; max-width: none; margin: 0; display: grid; gap: 18px; }
.profile-heading, .card-heading, .form-actions, .theme-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.profile-heading p { margin: 0; color: #2d8cf0; font-size: 13px; font-weight: 800; }
.profile-heading h2 { margin: 4px 0 0; color: #17233d; font-size: 26px; font-weight: 800; }
.profile-grid { display: grid; grid-template-columns: minmax(360px, .75fr) minmax(560px, 1.25fr); gap: 14px; align-items: start; }
.profile-card { min-width: 0; border: 1px solid #e0eaf2; border-radius: 8px; background: #fff; box-shadow: 0 2px 8px rgba(23, 35, 61, .04); padding: 16px; }
.account-card { display: grid; gap: 16px; }
.account-card header { display: flex; align-items: center; gap: 12px; }
.avatar-mark { display: grid; place-items: center; width: 52px; height: 52px; border-radius: 8px; background: linear-gradient(135deg, #2d8cf0, #5ac8fa); color: #fff; font-size: 22px; font-weight: 900; }
.account-card h3, .card-heading h3 { margin: 0; color: #24364b; font-size: 16px; font-weight: 800; }
.account-card header span, .card-heading span, .preference-card p { color: #718096; font-size: 12px; }
.account-card dl { display: grid; gap: 10px; margin: 0; }
.account-card dl div { display: flex; align-items: center; justify-content: space-between; gap: 12px; border: 1px solid #e6edf3; border-radius: 6px; background: #f9fbfd; padding: 11px 12px; }
.account-card dt { color: #718096; font-size: 12px; }
.account-card dd { margin: 0; color: #24364b; font-size: 13px; font-weight: 700; overflow-wrap: anywhere; }
.profile-card :deep(.el-form) { margin-top: 14px; }
.profile-card :deep(.el-alert) { margin: 14px 0; border-radius: 8px; }
.form-actions { justify-content: flex-end; }
.theme-row { border: 1px solid #e6edf3; border-radius: 8px; background: #f9fbfd; padding: 14px; color: #24364b; font-weight: 800; }
.preference-card p { margin: 12px 0 0; line-height: 1.7; }
:global(.dark) .profile-heading h2, :global(.dark) .account-card h3, :global(.dark) .card-heading h3, :global(.dark) .account-card dd, :global(.dark) .theme-row { color: #f4f8fc; }
:global(.dark) .profile-card { border-color: #2a4056; background: #142131; }
:global(.dark) .account-card dl div, :global(.dark) .theme-row { border-color: #2d4258; background: #17293a; }
:global(.dark) .profile-card {
  --el-fill-color-blank: #142131;
  --el-fill-color-light: #17293a;
  --el-bg-color: #142131;
  --el-text-color-primary: #f4f8fc;
  --el-text-color-regular: #b8c7d8;
  --el-border-color: #2a4056;
  --el-border-color-light: #2d4258;
}
@media (max-width: 1180px) { .profile-grid { grid-template-columns: 1fr; } }
@media (max-width: 620px) { .profile-heading, .form-actions { align-items: stretch; flex-direction: column; }.profile-heading { align-items: flex-start; }.form-actions :deep(.el-button) { margin: 0; width: 100%; }.account-card dl div, .theme-row { align-items: flex-start; flex-direction: column; } }
</style>
