<template>
  <el-dialog
    :model-value="modelValue"
    :title="patient?.id ? '编辑患者档案' : '新建患者档案'"
    width="min(640px, calc(100vw - 32px))"
    destroy-on-close
    @update:model-value="emit('update:modelValue', $event)"
    @closed="resetForm"
  >
    <el-form ref="formRef" :model="form" :rules="rules" label-position="top" @submit.prevent="submit">
      <div class="patient-form-grid">
        <el-form-item label="患者姓名" prop="name">
          <el-input v-model="form.name" maxlength="40" clearable placeholder="请输入患者姓名" />
        </el-form-item>
        <el-form-item label="病历号" prop="medicalNo">
          <el-input v-model="form.medicalNo" maxlength="40" clearable placeholder="请输入唯一病历号" />
        </el-form-item>
        <el-form-item label="年龄" prop="age">
          <el-input-number v-model="form.age" :min="18" :max="100" :precision="0" controls-position="right" />
        </el-form-item>
        <el-form-item label="随访状态" prop="followUpStatus">
          <el-select v-model="form.followUpStatus">
            <el-option label="待随访" value="pending" />
            <el-option label="已预约" value="scheduled" />
            <el-option label="已完成" value="completed" />
          </el-select>
        </el-form-item>
        <el-form-item class="wide-field" label="联系电话" prop="phone">
          <el-input v-model="form.phone" maxlength="30" clearable placeholder="选填" />
        </el-form-item>
        <el-form-item class="wide-field" label="HPV/TCT 初筛备注" prop="hpvTct">
          <el-input v-model="form.hpvTct" :rows="3" maxlength="300" show-word-limit type="textarea" placeholder="选填" />
        </el-form-item>
      </div>
    </el-form>

    <template #footer>
      <div class="dialog-actions">
        <el-button @click="emit('update:modelValue', false)">取消</el-button>
        <el-button type="primary" @click="submit">保存档案</el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup>
import { nextTick, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { normalizePatientInput, validatePatient } from '../domain/patients'

const props = defineProps({
  modelValue: Boolean,
  patient: { type: Object, default: null },
  patients: { type: Array, default: () => [] },
  savePatient: { type: Function, required: true }
})

const emit = defineEmits(['update:modelValue', 'saved'])
const formRef = ref(null)
const form = reactive(emptyPatient())

const rules = {
  name: [{ required: true, message: '请输入患者姓名', trigger: 'blur' }],
  medicalNo: [
    { required: true, message: '请输入病历号', trigger: 'blur' },
    { validator: validateMedicalNo, trigger: 'blur' }
  ],
  age: [{ validator: validateAge, trigger: 'change' }],
  followUpStatus: [{ required: true, message: '请选择随访状态', trigger: 'change' }]
}

watch(
  () => [props.modelValue, props.patient?.id],
  ([visible]) => {
    if (visible) resetForm()
  },
  { immediate: true }
)

function emptyPatient() {
  return { id: undefined, name: '', medicalNo: '', age: null, phone: '', hpvTct: '', followUpStatus: 'pending' }
}

function resetForm() {
  const patient = props.patient ? normalizePatientInput(props.patient) : emptyPatient()
  Object.assign(form, emptyPatient(), {
    id: patient.id,
    name: patient.name,
    medicalNo: patient.medicalNo,
    age: patient.age,
    phone: patient.phone,
    hpvTct: patient.hpvTct,
    followUpStatus: patient.followUpStatus
  })
  nextTick(() => formRef.value?.clearValidate())
}

function validateAge(_rule, value, callback) {
  const result = validatePatient({ ...form, age: value, name: form.name || '患者', medicalNo: form.medicalNo || '临时病历号' })
  callback(result.field === 'age' ? new Error(result.message) : undefined)
}

function validateMedicalNo(_rule, value, callback) {
  const result = validatePatient({
    ...form,
    name: form.name || '患者',
    medicalNo: value,
    age: Number.isInteger(form.age) ? form.age : 18,
    followUpStatus: form.followUpStatus || 'pending'
  }, { patients: props.patients })
  callback(result.field === 'medicalNo' ? new Error(result.message) : undefined)
}

async function submit() {
  try {
    await formRef.value?.validate()
  } catch {
    return
  }

  const validation = validatePatient(form, { patients: props.patients })
  if (!validation.valid) {
    formRef.value?.validateField(validation.field).catch(() => undefined)
    ElMessage.error(validation.message)
    return
  }

  try {
    const saved = props.savePatient(validation.value)
    emit('saved', saved)
    emit('update:modelValue', false)
    ElMessage.success('患者档案已保存')
  } catch (error) {
    formRef.value?.validateField('medicalNo').catch(() => undefined)
    ElMessage.error(error.message || '保存患者档案失败')
  }
}
</script>

<style scoped>
.patient-form-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: 16px; }
.patient-form-grid :deep(.el-input-number), .patient-form-grid :deep(.el-select) { width: 100%; }
.wide-field { grid-column: 1 / -1; }
.dialog-actions { display: flex; justify-content: flex-end; gap: 10px; }
@media (max-width: 620px) { .patient-form-grid { grid-template-columns: 1fr; }.wide-field { grid-column: auto; } }
</style>
