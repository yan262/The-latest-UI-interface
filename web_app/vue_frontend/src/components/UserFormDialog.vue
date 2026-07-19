<template>
  <el-dialog
    :model-value="modelValue"
    :title="user ? '编辑用户' : '新增用户'"
    width="min(620px, calc(100vw - 32px))"
    @update:model-value="emit('update:modelValue', $event)"
    @closed="resetForm"
  >
    <el-form label-position="top" :model="form" @submit.prevent="submit">
      <div class="user-form-grid">
        <el-form-item label="用户名" :error="errorFor('username')">
          <el-input v-model="form.username" maxlength="32" autocomplete="off" />
        </el-form-item>
        <el-form-item label="显示名称" :error="errorFor('displayName')">
          <el-input v-model="form.displayName" maxlength="40" autocomplete="off" />
        </el-form-item>
        <el-form-item label="角色" :error="errorFor('role')">
          <el-select v-model="form.role">
            <el-option label="医生" value="doctor" />
            <el-option label="管理员" value="admin" />
          </el-select>
        </el-form-item>
        <el-form-item label="所属科室" :error="errorFor('department')">
          <el-input v-model="form.department" maxlength="40" autocomplete="off" />
        </el-form-item>
        <template v-if="!user">
          <el-form-item label="初始密码" :error="errorFor('password')">
            <el-input v-model="form.password" maxlength="32" autocomplete="new-password" placeholder="至少 6 位" show-password />
          </el-form-item>
          <el-form-item label="确认密码" :error="errorFor('confirmPassword')">
            <el-input v-model="form.confirmPassword" maxlength="32" autocomplete="new-password" placeholder="再次输入初始密码" show-password />
          </el-form-item>
        </template>
        <el-form-item label="启用状态" :error="errorFor('enabled')">
          <el-switch v-model="form.enabled" active-text="启用" inactive-text="停用" />
        </el-form-item>
      </div>
    </el-form>
    <template #footer>
      <div class="dialog-actions">
        <el-button @click="emit('update:modelValue', false)">取消</el-button>
        <el-button type="primary" @click="submit">保存用户</el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup>
import { reactive, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { validateAdminUserSave } from '../domain/admin'

const props = defineProps({
  modelValue: Boolean,
  user: { type: Object, default: null },
  users: { type: Array, default: () => [] },
  session: { type: Object, default: () => ({}) },
  saveUser: { type: Function, required: true }
})
const emit = defineEmits(['update:modelValue', 'saved'])
const form = reactive(defaultForm())
const errors = reactive({})

watch(() => [props.modelValue, props.user], ([visible]) => {
  if (visible) resetForm()
}, { deep: true })

function defaultForm() {
  return {
    id: undefined,
    username: '',
    displayName: '',
    role: 'doctor',
    department: '',
    password: '',
    confirmPassword: '',
    enabled: true
  }
}

function resetForm() {
  Object.assign(form, defaultForm(), props.user ? { ...props.user, password: '', confirmPassword: '' } : {})
  Object.keys(errors).forEach((key) => delete errors[key])
}

function errorFor(field) {
  return errors[field] ?? ''
}

function submit() {
  const result = validateAdminUserSave(form, props.users, props.session)
  Object.keys(errors).forEach((key) => delete errors[key])
  if (!result.valid) {
    errors[result.field] = result.message
    return
  }

  try {
    const saved = props.saveUser(result.value)
    emit('saved', saved)
    emit('update:modelValue', false)
    ElMessage.success(props.user ? '用户信息已更新' : '用户已创建')
  } catch (error) {
    errors.username = error.message || '保存用户失败'
  }
}
</script>

<style scoped>
.user-form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 14px;
}

.user-form-grid :deep(.el-select) {
  width: 100%;
}

.dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

@media (max-width: 620px) {
  .user-form-grid {
    grid-template-columns: 1fr;
  }
}
</style>
