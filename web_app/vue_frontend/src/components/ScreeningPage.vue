<template>
  <div class="screening-page">
    <section class="content-card patient-card">
      <h3>患者信息录入</h3>
      <div class="patient-form">
        <el-input v-model="patientForm.name" placeholder="患者姓名" clearable :disabled="isInferring" />
        <el-input-number v-model="patientForm.age" :min="0" :max="150" controls-position="right" placeholder="年龄" :disabled="isInferring" />
        <el-input v-model="patientForm.medicalNo" placeholder="病历号" clearable :disabled="isInferring" @blur="linkPatientByMedicalNo" />
        <el-date-picker v-model="patientForm.examDate" type="date" value-format="YYYY-MM-DD" placeholder="检查日期" :disabled="isInferring" />
        <el-input v-model="patientForm.hpvTct" placeholder="HPV/TCT初筛结果（可选）" clearable :disabled="isInferring" />
      </div>
    </section>

    <section class="screening-grid">
      <aside class="image-console medical-film-console">
        <div class="console-head">
          <div>
            <h3>多图上传区</h3>
            <p>单次上传同一患者全部阴道镜图像（3-4张）</p>
          </div>
          <el-button v-if="selectedImages.length" text type="danger" :icon="Delete" :disabled="isInferring" @click="clearImages">
            清空
          </el-button>
        </div>

        <div
          class="upload-console"
          :class="{ active: isDragging, disabled: isInferring }"
          role="button"
          :tabindex="isInferring ? -1 : 0"
          :aria-disabled="isInferring"
          @click="openFilePicker"
          @dragover.prevent="handleDragOver"
          @dragleave.prevent="isDragging = false"
          @drop.prevent="handleDrop"
        >
          <el-icon><UploadFilled /></el-icon>
          <strong>导入同一患者阴道镜图像</strong>
          <span>支持 jpg/jpeg/png，单图不超过 {{ maxSizeMb }}MB</span>
          <input
            ref="fileInput"
            hidden
            type="file"
            accept=".jpg,.jpeg,.png,image/jpeg,image/png"
            multiple
            :disabled="isInferring"
            @change="handleFileSelect"
          />
        </div>

        <div class="film-strip" aria-label="已选图像">
          <div v-for="index in 4" :key="index" class="film-card" :class="{ empty: !selectedImages[index - 1] }">
            <button v-if="selectedImages[index - 1]" type="button" @click="openPreview(index - 1)">
              <img :src="selectedImages[index - 1].url" :alt="selectedImages[index - 1].file.name" />
            </button>
            <button v-else type="button" class="empty-slot" :disabled="isInferring" @click="openFilePicker">
              <el-icon><UploadFilled /></el-icon>
              <span>图像 {{ index }}</span>
            </button>
            <span v-if="selectedImages[index - 1]">{{ index }}</span>
            <button v-if="selectedImages[index - 1]" class="remove" type="button" :disabled="isInferring" @click="removeImage(index - 1)">
              <el-icon><Close /></el-icon>
            </button>
          </div>
        </div>
      </aside>

      <section class="diagnosis-console">
        <div class="diagnosis-head">
          <div>
            <h3>AI筛查结果</h3>
            <p>Normal / Abnormal 二分类概率与辅助建议</p>
          </div>
          <el-button
            type="primary"
            :loading="isInferring"
            :disabled="!canDiagnose"
            @click="runDiagnosis"
          >
            {{ isInferring ? '模型推理中' : '开始AI筛查' }}
          </el-button>
        </div>

        <div class="process-strip" aria-label="AI筛查流程">
          <span v-for="step in workflowSteps" :key="step" class="process-step">{{ step }}</span>
        </div>

        <div v-if="!result && !isInferring" class="empty-result">
          <el-icon><DataAnalysis /></el-icon>
          <strong>等待上传图像并启动筛查</strong>
          <span>结果将在此展示诊断结论、概率图、耗时与参考建议。</span>
        </div>
        <div v-else-if="isInferring" class="empty-result">
          <el-icon class="loading-spin"><Loading /></el-icon>
          <strong>AI模型推理中</strong>
          <span>正在进行多图特征提取与注意力融合。</span>
        </div>
        <div v-else class="result-report" :class="isAbnormal ? 'abnormal' : 'normal'">
          <div>
            <p class="eyebrow">Diagnosis conclusion</p>
            <h2>{{ diagnosisText }}</h2>
            <div v-if="isAbnormal" class="clinical-alert">建议结合阴道镜所见、HPV/TCT 结果与病理活检进一步确认。</div>
            <p>{{ isAbnormal ? '建议结合临床信息并进一步活检确认。' : '建议结合临床检查与随访策略综合判断。' }}</p>
            <div class="report-actions">
              <el-button type="primary" plain :icon="Download" @click="exportTxt">导出TXT</el-button>
              <el-button :icon="RefreshLeft" @click="clearCurrentResult">重新诊断</el-button>
            </div>
          </div>
          <div>
            <div ref="chartEl" class="chart-box"></div>
            <div class="result-metrics">
              <div><span>Normal</span><strong>{{ toPercent(result.normalProb) }}</strong></div>
              <div><span>Abnormal</span><strong>{{ toPercent(result.abnormalProb) }}</strong></div>
              <div><span>推理耗时</span><strong>{{ formatSeconds(result.inferenceTime) }}</strong></div>
              <div><span>图片数量</span><strong>{{ result.imageCount }}张</strong></div>
            </div>
          </div>
        </div>
      </section>
    </section>

    <el-dialog v-model="previewVisible" fullscreen destroy-on-close>
      <div class="preview-stage">
        <img :src="previewUrl" alt="原图预览" />
      </div>
    </el-dialog>
    <el-dialog v-model="errorVisible" title="诊断失败" width="460px">
      <p>{{ errorMessage }}</p>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  Close,
  DataAnalysis,
  Delete,
  Download,
  Loading,
  RefreshLeft,
  UploadFilled
} from '@element-plus/icons-vue'
import {
  createDiagnosisRequestFingerprint,
  createScreeningRecord,
  hasDiagnosisContextChanged,
  isDiagnosisRequestCurrent as matchesCurrentDiagnosisRequest
} from '../domain/recordFactory'
import { normalizePrediction, validateImageMeta } from '../domain/validators'
import { inferenceService } from '../services/inferenceService'

const props = defineProps({
  isDark: Boolean,
  modelInfo: Object,
  patients: {
    type: Array,
    default: () => []
  },
  screeningPrefill: {
    type: Object,
    default: null
  },
  saveDiagnosis: {
    type: Function,
    required: true
  },
  clearScreeningPrefill: {
    type: Function,
    required: true
  }
})

const maxSizeMb = 10
const workflowSteps = ['图像校验', '特征提取', '多图融合', '结果生成']
const selectedImages = ref([])
const patientForm = reactive({
  name: '',
  age: null,
  medicalNo: '',
  examDate: '',
  hpvTct: ''
})
const fileInput = ref(null)
const isDragging = ref(false)
const isInferring = ref(false)
const result = ref(null)
const diagnosisRecord = ref(null)
const chartEl = ref(null)
const previewVisible = ref(false)
const previewUrl = ref('')
const errorVisible = ref(false)
const errorMessage = ref('')
let chart = null
let isApplyingPatientContext = false
let contextVersion = 0
let echartsModule = null

const isAbnormal = computed(() => result.value?.prediction === 1 || result.value?.prediction_label === 'Abnormal')
const diagnosisText = computed(() => (isAbnormal.value ? '宫颈异常（建议进一步活检）' : '正常宫颈'))
const hasRequiredPatientFields = computed(() => patientForm.name.trim() && patientForm.medicalNo.trim())
const canDiagnose = computed(() => (
  Boolean(hasRequiredPatientFields.value) &&
  selectedImages.value.length >= 3 &&
  selectedImages.value.length <= 4 &&
  !isInferring.value
))

onBeforeUnmount(() => {
  contextVersion += 1
  revokeImageUrls(selectedImages.value)
  chart?.dispose()
})

watch(
  () => props.isDark,
  () => {
    if (result.value) nextTick(renderChart)
  }
)

watch(
  () => props.screeningPrefill,
  (prefill) => {
    if (!prefill) return
    applyPatient(findPatient(prefill.medicalNo) ?? prefill)
    props.clearScreeningPrefill()
  },
  { immediate: true, flush: 'sync' }
)

watch(
  () => patientForm.medicalNo,
  () => linkPatientByMedicalNo()
)

watch(
  () => [patientForm.name, patientForm.medicalNo, patientForm.age, patientForm.examDate, patientForm.hpvTct],
  () => {
    if (!isApplyingPatientContext) invalidateDiagnosisContext()
  },
  { flush: 'sync' }
)

function normalizedMedicalNo(value) {
  return String(value ?? '').trim().toLocaleLowerCase()
}

function findPatient(medicalNo) {
  const target = normalizedMedicalNo(medicalNo)
  return target ? props.patients.find((patient) => normalizedMedicalNo(patient.medicalNo) === target) : null
}

function applyPatient(patient = {}) {
  const before = capturePatientContext()
  isApplyingPatientContext = true
  try {
    patientForm.name = String(patient.name ?? '')
    patientForm.age = patient.age ?? null
    patientForm.medicalNo = String(patient.medicalNo ?? '')
    patientForm.examDate = patient.examDate ?? ''
    patientForm.hpvTct = String(patient.hpvTct ?? '')
  } finally {
    isApplyingPatientContext = false
  }
  if (hasDiagnosisContextChanged(before, patientForm)) invalidateDiagnosisContext()
}

function linkPatientByMedicalNo() {
  const patient = findPatient(patientForm.medicalNo)
  if (patient) applyPatient(patient)
}

function addFiles(files) {
  if (isInferring.value) return
  let addedValidImage = false
  for (const file of Array.from(files)) {
    const validation = validateImageMeta(file, selectedImages.value.map((item) => item.file))
    if (!validation.valid) {
      ElMessage.warning(`${file.name || '该文件'}：${validation.message}`)
      continue
    }

    selectedImages.value.push({
      id: `${validation.identity}-${Date.now()}-${Math.random()}`,
      file,
      url: URL.createObjectURL(file)
    })
    addedValidImage = true
  }
  if (addedValidImage) invalidateDiagnosisContext()
  if (selectedImages.value.length && (selectedImages.value.length < 3 || selectedImages.value.length > 4)) {
    ElMessage.info('建议单次上传同一患者全部阴道镜图像（3-4张）')
  }
}

function handleFileSelect(event) {
  addFiles(event.target.files || [])
  event.target.value = ''
}

function openFilePicker() {
  if (!isInferring.value) fileInput.value?.click()
}

function handleDragOver() {
  if (!isInferring.value) isDragging.value = true
}

function handleDrop(event) {
  isDragging.value = false
  if (isInferring.value) return
  addFiles(event.dataTransfer.files || [])
}

function removeImage(index) {
  if (isInferring.value) return
  const [removed] = selectedImages.value.splice(index, 1)
  if (removed) {
    if (previewUrl.value === removed.url) {
      previewVisible.value = false
      previewUrl.value = ''
    }
    URL.revokeObjectURL(removed.url)
  }
  if (removed) invalidateDiagnosisContext()
}

function clearImages() {
  if (isInferring.value || selectedImages.value.length === 0) return
  previewVisible.value = false
  previewUrl.value = ''
  revokeImageUrls(selectedImages.value)
  selectedImages.value = []
  invalidateDiagnosisContext()
}

function revokeImageUrls(images) {
  images.forEach((item) => URL.revokeObjectURL(item.url))
}

function openPreview(index) {
  previewUrl.value = selectedImages.value[index].url
  previewVisible.value = true
}

async function runDiagnosis() {
  if (!canDiagnose.value) {
    ElMessage.warning('请填写患者姓名和病历号，并上传 3-4 张有效图像后再开始诊断')
    return
  }
  const request = captureDiagnosisRequest()
  isInferring.value = true
  clearCurrentResult()

  try {
    const rawResult = await inferenceService.predict(request.files)
    if (!isDiagnosisRequestCurrent(request)) return
    const normalizedResult = normalizePrediction(rawResult, request.imageCount)
    const thumbnails = (await Promise.all(request.files.map(compressThumbnail))).filter(Boolean)
    if (!isDiagnosisRequestCurrent(request)) return
    const saved = props.saveDiagnosis(
      request.patient,
      createScreeningRecord(normalizedResult, request.patient, thumbnails)
    )
    result.value = normalizedResult
    diagnosisRecord.value = saved.record
    nextTick(() => {
      if (isDiagnosisRequestCurrent(request) && diagnosisRecord.value?.id === saved.record.id) renderChart()
    })
    ElMessage.success('AI筛查完成，记录已保存')
  } catch (error) {
    if (!isDiagnosisRequestCurrent(request)) return
    errorMessage.value = getErrorMessage(error)
    errorVisible.value = true
  } finally {
    isInferring.value = false
  }
}

function capturePatientContext() {
  const existingPatient = findPatient(patientForm.medicalNo)
  return {
    id: existingPatient?.id,
    name: patientForm.name.trim(),
    age: patientForm.age,
    medicalNo: patientForm.medicalNo.trim(),
    examDate: patientForm.examDate || '',
    hpvTct: patientForm.hpvTct.trim()
  }
}

function currentFiles() {
  return selectedImages.value.map((item) => item.file)
}

function captureDiagnosisRequest() {
  const files = currentFiles()
  const patient = capturePatientContext()
  return {
    version: contextVersion,
    files,
    patient,
    imageCount: files.length,
    fingerprint: createDiagnosisRequestFingerprint(patient, files)
  }
}

function isDiagnosisRequestCurrent(request) {
  return matchesCurrentDiagnosisRequest(
    request,
    contextVersion,
    createDiagnosisRequestFingerprint(patientForm, currentFiles())
  )
}

function invalidateDiagnosisContext() {
  contextVersion += 1
  clearCurrentResult()
}

function getErrorMessage(error) {
  if (error.code === 'ECONNABORTED' || /timeout/i.test(error.message)) return '请求超时，请检查推理服务后重试。'
  if (error.response?.data?.detail) return `服务返回错误：${String(error.response.data.detail)}`
  if (error.response) return `服务响应异常（HTTP ${error.response.status}），请稍后重试。`
  if (error.request || error.message === 'Network Error') return '网络连接失败，无法访问推理服务。'
  if (/预测概率格式异常/.test(error.message)) return 'AI 返回结果格式异常，请重新提交或联系系统管理员。'
  return error.message || '图像处理或推理失败，请检查图像后重试。'
}

async function loadEcharts() {
  if (!echartsModule) {
    const [
      { init, use },
      { install: installBarChart },
      { install: installGrid },
      { install: installTooltip },
      { install: installCanvasRenderer }
    ] = await Promise.all([
      import('echarts/core'),
      import('echarts/lib/chart/bar/install.js'),
      import('echarts/lib/component/grid/install.js'),
      import('echarts/lib/component/tooltip/install.js'),
      import('echarts/lib/renderer/installCanvasRenderer.js')
    ])
    use([installBarChart, installGrid, installTooltip, installCanvasRenderer])
    echartsModule = { init }
  }
  return echartsModule
}

async function renderChart() {
  if (!chartEl.value || !result.value) return
  const echarts = await loadEcharts()
  if (!chartEl.value || !result.value) return
  chart?.dispose()
  chart = echarts.init(chartEl.value, props.isDark ? 'dark' : undefined)
  chart.setOption({
    grid: { left: 42, right: 20, top: 28, bottom: 34 },
    tooltip: { trigger: 'axis', valueFormatter: (value) => `${Number(value).toFixed(2)}%` },
    xAxis: { type: 'category', data: ['Normal', 'Abnormal'], axisTick: { show: false } },
    yAxis: { type: 'value', min: 0, max: 100, axisLabel: { formatter: '{value}%' } },
    series: [
      {
        type: 'bar',
        barWidth: 64,
        data: [
          { value: result.value.normalProb * 100, itemStyle: { color: '#2d8cf0', borderRadius: [8, 8, 0, 0] } },
          { value: result.value.abnormalProb * 100, itemStyle: { color: '#f9735b', borderRadius: [8, 8, 0, 0] } }
        ],
        label: { show: true, position: 'top', formatter: ({ value }) => `${Number(value).toFixed(1)}%`, fontWeight: 700 }
      }
    ]
  })
}

function compressThumbnail(file) {
  return new Promise((resolve) => {
    const url = URL.createObjectURL(file)
    const image = new Image()
    image.onload = () => {
      try {
        const maxDimension = 480
        const scale = Math.min(1, maxDimension / Math.max(image.naturalWidth, image.naturalHeight))
        const canvas = document.createElement('canvas')
        canvas.width = Math.max(1, Math.round(image.naturalWidth * scale))
        canvas.height = Math.max(1, Math.round(image.naturalHeight * scale))
        const context = canvas.getContext('2d')
        if (!context) throw new Error('Canvas unavailable')
        context.drawImage(image, 0, 0, canvas.width, canvas.height)
        resolve(canvas.toDataURL('image/jpeg', 0.72))
      } catch {
        resolve('')
      } finally {
        URL.revokeObjectURL(url)
      }
    }
    image.onerror = () => {
      URL.revokeObjectURL(url)
      resolve('')
    }
    image.src = url
  })
}

function exportTxt() {
  const record = diagnosisRecord.value
  if (!record) return
  const patientSnapshot = record.patientSnapshot ?? {}
  const exportDiagnosisText = Number(record.prediction) === 1 ? '宫颈异常（建议进一步活检）' : '正常宫颈'
  const text = [
    '阴道镜宫颈癌AI辅助筛查结果',
    `患者姓名：${record.patientName || patientSnapshot.name || ''}`,
    `病历号：${record.medicalNo || patientSnapshot.medicalNo || ''}`,
    `年龄：${record.age ?? patientSnapshot.age ?? '未填写'}`,
    `HPV/TCT初筛结果：${record.hpvTct || patientSnapshot.hpvTct || '未填写'}`,
    `诊断结论：${exportDiagnosisText}`,
    `Normal概率：${toPercent(record.normalProb)}`,
    `Abnormal概率：${toPercent(record.abnormalProb)}`,
    `推理耗时：${formatSeconds(record.inferenceTime)}`,
    `上传图片：${record.imageCount}张`,
    `检查时间：${record.examDate || patientSnapshot.examDate || '未填写'}`,
    `诊断时间：${record.createdAt}`,
    '说明：本结果仅供科研演示与教学参考，不可替代专业医师诊断。'
  ].join('\n')
  const blob = new Blob([`\uFEFF${text}`], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `screening_result_${Date.now()}.txt`
  link.click()
  URL.revokeObjectURL(url)
}

function clearCurrentResult() {
  result.value = null
  diagnosisRecord.value = null
  chart?.dispose()
  chart = null
}

function toPercent(value) {
  return `${(Number(value || 0) * 100).toFixed(2)}%`
}

function formatSeconds(value) {
  return `${Number(value || 0).toFixed(3)} s`
}
</script>

<style scoped>
.screening-page {
  display: grid;
  gap: 18px;
}

.content-card {
  border: 1px solid #e6ebf2;
  border-radius: 8px;
  background:
    linear-gradient(90deg, rgba(45, 140, 240, .07), transparent 38%),
    #fff;
  box-shadow: 0 2px 8px rgba(23, 35, 61, 0.04);
  padding: 20px;
}

.content-card h3 {
  font-size: 20px;
  font-weight: 800;
  color: #17233d;
}

.patient-form {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 12px;
  margin-top: 14px;
}

.patient-form .el-input-number {
  width: 100%;
}

.screening-grid {
  display: grid;
  grid-template-columns: minmax(360px, 440px) 1fr;
  gap: 18px;
}

.image-console {
  overflow: hidden;
  border-radius: 8px;
  border: 1px solid rgba(121, 195, 236, .18);
  background:
    linear-gradient(180deg, rgba(41, 86, 122, .35), transparent 36%),
    #07111b;
  color: #e8f4fb;
  box-shadow: 0 14px 34px rgba(11, 22, 34, 0.22);
}

.console-head,
.diagnosis-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 18px;
}

.console-head h3,
.diagnosis-head h3 {
  font-size: 18px;
  font-weight: 800;
}

.console-head p,
.diagnosis-head p {
  margin-top: 4px;
  color: #93a9bd;
  font-size: 13px;
}

.diagnosis-head p {
  color: #718096;
}

.upload-console {
  min-height: 230px;
  margin: 0 18px 18px;
  display: grid;
  place-items: center;
  align-content: center;
  gap: 10px;
  border: 2px dashed rgba(78, 163, 216, 0.58);
  border-radius: 8px;
  background:
    radial-gradient(circle at 50% 0%, rgba(78, 163, 216, 0.16), transparent 44%),
    #07111b;
  cursor: pointer;
  text-align: center;
  transition: border-color .16s ease, transform .16s ease, background .16s ease;
}

.upload-console .el-icon {
  font-size: 42px;
  color: #79c3ec;
}

.upload-console span {
  color: #a9bfd1;
}

.upload-console.active,
.upload-console:hover {
  border-color: #79c3ec;
  transform: translateY(-1px);
}

.upload-console.disabled {
  opacity: 0.68;
  cursor: not-allowed;
}

.upload-console.disabled:hover {
  border-color: rgba(78, 163, 216, 0.58);
}

.film-strip {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  padding: 0 18px 18px;
}

.film-card {
  position: relative;
  overflow: hidden;
  border-radius: 8px;
  border: 1px solid rgba(121, 195, 236, 0.22);
  background: #050b12;
}

.film-card button:first-child {
  width: 100%;
  border: 0;
  padding: 0;
  background: transparent;
  cursor: zoom-in;
}

.film-card.empty {
  min-height: 132px;
  border-style: dashed;
}

.film-card .empty-slot {
  width: 100%;
  min-height: 132px;
  display: grid;
  place-items: center;
  align-content: center;
  gap: 6px;
  border: 0;
  background: transparent;
  color: #79c3ec;
  cursor: pointer;
}

.film-card .empty-slot .el-icon {
  font-size: 22px;
}

.film-card .empty-slot span {
  position: static;
  width: auto;
  height: auto;
  background: transparent;
  color: #a9bfd1;
  font-size: 12px;
}

.film-card img {
  width: 100%;
  height: 132px;
  display: block;
  object-fit: cover;
}

.film-card span,
.film-card .remove {
  position: absolute;
  display: grid;
  place-items: center;
  background: rgba(5, 11, 18, 0.72);
  color: #fff;
}

.film-card span {
  left: 8px;
  bottom: 8px;
  width: 24px;
  height: 24px;
  border-radius: 6px;
}

.film-card .remove {
  right: 8px;
  top: 8px;
  border: 0;
  border-radius: 999px;
  width: 26px;
  height: 26px;
  cursor: pointer;
}

.film-card button:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

.diagnosis-console {
  border: 1px solid #e6ebf2;
  border-radius: 8px;
  background: #fff;
  overflow: hidden;
}

.process-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(110px, 1fr));
  gap: 8px;
  padding: 0 18px 18px;
}

.process-step {
  min-height: 34px;
  display: grid;
  place-items: center;
  border: 1px solid #dcebf8;
  border-radius: 8px;
  background: #f7fbff;
  color: #315a82;
  font-size: 12px;
  font-weight: 800;
}

.empty-result {
  min-height: 330px;
  display: grid;
  place-items: center;
  align-content: center;
  gap: 12px;
  color: #718096;
  text-align: center;
}

.empty-result .el-icon {
  font-size: 48px;
  color: #2d8cf0;
}

.result-report {
  display: grid;
  grid-template-columns: minmax(280px, 390px) 1fr;
  gap: 22px;
  margin: 0 18px 18px;
  border-left: 6px solid #2d8cf0;
  border-radius: 8px;
  background:
    linear-gradient(135deg, rgba(45, 140, 240, .10), transparent 45%),
    #f8fbff;
  padding: 22px;
}

.result-report.abnormal {
  border-left-color: #f9735b;
  background:
    linear-gradient(135deg, rgba(249, 115, 91, .14), transparent 48%),
    #fff7f3;
}

.clinical-alert {
  margin-top: 14px;
  border: 1px solid #ffd1c4;
  border-radius: 8px;
  background: #fff1ec;
  color: #b8432a;
  padding: 10px 12px;
  font-size: 13px;
  line-height: 1.55;
}

.eyebrow {
  color: #2d8cf0;
  font-size: 12px;
  font-weight: 800;
  text-transform: uppercase;
}

.result-report h2 {
  margin-top: 8px;
  font-size: clamp(30px, 4vw, 44px);
  font-weight: 900;
  color: #17233d;
}

.result-report p {
  margin-top: 10px;
  color: #4b5b70;
}

.report-actions {
  display: flex;
  gap: 10px;
  margin-top: 20px;
  flex-wrap: wrap;
}

.chart-box {
  height: 260px;
  border: 1px solid #e6ebf2;
  border-radius: 8px;
  background: #fff;
}

.result-metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  margin-top: 12px;
}

.result-metrics div {
  border: 1px solid #e6ebf2;
  border-radius: 8px;
  background: #fff;
  padding: 12px;
}

.result-metrics span,
.result-metrics strong {
  display: block;
}

.result-metrics span {
  color: #718096;
  font-size: 12px;
}

.result-metrics strong {
  margin-top: 6px;
  color: #17233d;
  font-size: 18px;
}

.preview-stage {
  display: grid;
  min-height: 82vh;
  place-items: center;
  background: #000;
}

.preview-stage img {
  max-width: 94vw;
  max-height: 86vh;
  border-radius: 8px;
  object-fit: contain;
}

.loading-spin {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

@media (max-width: 1100px) {
  .screening-grid,
  .result-report {
    grid-template-columns: 1fr;
  }

  .patient-form,
  .result-metrics,
  .process-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .patient-form,
  .result-metrics,
  .process-strip {
    grid-template-columns: 1fr;
  }
}
</style>
