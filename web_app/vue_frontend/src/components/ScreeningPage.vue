<template>
  <div class="screening-page">
    <section class="content-card patient-card">
      <h3>患者信息录入</h3>
      <div class="patient-form">
        <el-input placeholder="患者姓名" />
        <el-input placeholder="年龄" />
        <el-input placeholder="病历号" />
        <el-date-picker type="date" placeholder="检查日期" />
        <el-input placeholder="HPV/TCT初筛结果（可选）" />
      </div>
    </section>

    <section class="screening-grid">
      <aside class="image-console">
        <div class="console-head">
          <div>
            <h3>多图上传区</h3>
            <p>单次上传同一患者全部阴道镜图像（3-4张）</p>
          </div>
          <el-button v-if="selectedImages.length" text type="danger" :icon="Delete" @click="clearImages">
            清空
          </el-button>
        </div>

        <div
          class="upload-console"
          :class="{ active: isDragging }"
          role="button"
          tabindex="0"
          @click="fileInput?.click()"
          @dragover.prevent="isDragging = true"
          @dragleave.prevent="isDragging = false"
          @drop.prevent="handleDrop"
        >
          <el-icon><UploadFilled /></el-icon>
          <strong>点击选择或拖拽多张图片</strong>
          <span>支持 jpg/jpeg/png，单图不超过 {{ maxSizeMb }}MB</span>
          <input
            ref="fileInput"
            hidden
            type="file"
            accept=".jpg,.jpeg,.png,image/jpeg,image/png"
            multiple
            @change="handleFileSelect"
          />
        </div>

        <div v-if="selectedImages.length" class="film-strip">
          <div v-for="(item, index) in selectedImages" :key="item.id" class="film-card">
            <button type="button" @click="openPreview(index)">
              <img :src="item.url" :alt="item.file.name" />
            </button>
            <span>{{ index + 1 }}</span>
            <button class="remove" type="button" @click="removeImage(index)">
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
            :disabled="!selectedImages.length || isInferring"
            @click="runDiagnosis"
          >
            {{ isInferring ? '模型推理中' : '开始AI筛查' }}
          </el-button>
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
            <p>{{ isAbnormal ? '建议结合临床信息并进一步活检确认。' : '建议结合临床检查与随访策略综合判断。' }}</p>
            <div class="report-actions">
              <el-button type="primary" plain :icon="Download" @click="exportTxt">导出TXT</el-button>
              <el-button :icon="RefreshLeft" @click="clearCurrentResult">重新诊断</el-button>
            </div>
          </div>
          <div>
            <div ref="chartEl" class="chart-box"></div>
            <div class="result-metrics">
              <div><span>Normal</span><strong>{{ toPercent(result.normal_prob) }}</strong></div>
              <div><span>Abnormal</span><strong>{{ toPercent(result.abnormal_prob) }}</strong></div>
              <div><span>推理耗时</span><strong>{{ formatSeconds(result.inference_time) }}</strong></div>
              <div><span>图片数量</span><strong>{{ result.num_images }}张</strong></div>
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
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import axios from 'axios'
import * as echarts from 'echarts'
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

const props = defineProps({
  isDark: Boolean,
  modelInfo: Object
})

const emit = defineEmits(['diagnosed'])

const maxSizeMb = 10
const selectedImages = ref([])
const fileInput = ref(null)
const isDragging = ref(false)
const isInferring = ref(false)
const result = ref(null)
const chartEl = ref(null)
const previewVisible = ref(false)
const previewUrl = ref('')
const errorVisible = ref(false)
const errorMessage = ref('')
let chart = null

const isAbnormal = computed(() => result.value?.prediction === 1 || result.value?.prediction_label === 'Abnormal')
const diagnosisText = computed(() => (isAbnormal.value ? '宫颈异常（建议进一步活检）' : '正常宫颈'))

onBeforeUnmount(() => {
  selectedImages.value.forEach((item) => URL.revokeObjectURL(item.url))
  chart?.dispose()
})

watch(
  () => props.isDark,
  () => {
    if (result.value) nextTick(renderChart)
  }
)

function validateFile(file) {
  const extOk = /\.(jpe?g|png)$/i.test(file.name)
  if ((!['image/jpeg', 'image/png'].includes(file.type) && !extOk) || file.size > maxSizeMb * 1024 * 1024) {
    return `文件 ${file.name} 不符合 jpg/png 格式或 ${maxSizeMb}MB 大小限制`
  }
  return ''
}

function addFiles(files) {
  Array.from(files).forEach((file) => {
    const err = validateFile(file)
    if (err) {
      ElMessage.warning(err)
      return
    }
    selectedImages.value.push({
      id: `${file.name}-${file.size}-${Date.now()}-${Math.random()}`,
      file,
      url: URL.createObjectURL(file)
    })
  })
  if (selectedImages.value.length && (selectedImages.value.length < 3 || selectedImages.value.length > 4)) {
    ElMessage.info('建议单次上传同一患者全部阴道镜图像（3-4张）')
  }
}

function handleFileSelect(event) {
  addFiles(event.target.files || [])
  event.target.value = ''
}

function handleDrop(event) {
  isDragging.value = false
  addFiles(event.dataTransfer.files || [])
}

function removeImage(index) {
  URL.revokeObjectURL(selectedImages.value[index].url)
  selectedImages.value.splice(index, 1)
}

function clearImages() {
  selectedImages.value.forEach((item) => URL.revokeObjectURL(item.url))
  selectedImages.value = []
  result.value = null
  chart?.dispose()
  chart = null
}

function openPreview(index) {
  previewUrl.value = selectedImages.value[index].url
  previewVisible.value = true
}

async function runDiagnosis() {
  if (!selectedImages.value.length || isInferring.value) return
  isInferring.value = true
  result.value = null

  const formData = new FormData()
  selectedImages.value.forEach((item) => formData.append('files', item.file, item.file.name))

  try {
    const { data } = await axios.post('/api/predict', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 60000
    })
    result.value = normalizeResult(data)
    await nextTick()
    renderChart()
    const record = await buildRecord(result.value)
    emit('diagnosed', record)
    ElMessage.success('AI筛查完成，记录已保存')
  } catch (error) {
    errorMessage.value = getErrorMessage(error)
    errorVisible.value = true
  } finally {
    isInferring.value = false
  }
}

function normalizeResult(data) {
  return {
    prediction: Number(data.prediction ?? (data.prediction_label === 'Abnormal' ? 1 : 0)),
    prediction_label: data.prediction_label || (data.prediction === 1 ? 'Abnormal' : 'Normal'),
    normal_prob: Number(data.normal_prob ?? 0),
    abnormal_prob: Number(data.abnormal_prob ?? 0),
    inference_time: Number(data.inference_time ?? 0),
    num_images: Number(data.num_images ?? selectedImages.value.length),
    risk_level: data.risk_level || ''
  }
}

function getErrorMessage(error) {
  if (error.code === 'ECONNABORTED') return '请求超时，请检查后端推理服务或模型加载状态。'
  if (error.response?.data?.detail) return String(error.response.data.detail)
  if (error.response) return `后端异常：HTTP ${error.response.status}。`
  if (error.message === 'Network Error') return '网络错误：无法连接到 FastAPI 后端服务。'
  return error.message || '图片损坏、网络错误或后端异常导致推理失败。'
}

function renderChart() {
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
          { value: result.value.normal_prob * 100, itemStyle: { color: '#2d8cf0', borderRadius: [8, 8, 0, 0] } },
          { value: result.value.abnormal_prob * 100, itemStyle: { color: '#f9735b', borderRadius: [8, 8, 0, 0] } }
        ],
        label: { show: true, position: 'top', formatter: ({ value }) => `${Number(value).toFixed(1)}%`, fontWeight: 700 }
      }
    ]
  })
}

function createThumbnail(file) {
  return new Promise((resolve) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result))
    reader.onerror = () => resolve('')
    reader.readAsDataURL(file)
  })
}

async function buildRecord(data) {
  const thumbnails = await Promise.all(selectedImages.value.map((item) => createThumbnail(item.file)))
  return {
    id: crypto.randomUUID?.() || String(Date.now()),
    patient_name: '演示患者',
    medical_no: `P${Date.now().toString().slice(-6)}`,
    created_at: new Date().toLocaleString('zh-CN'),
    prediction: data.prediction,
    normal_prob: data.normal_prob,
    abnormal_prob: data.abnormal_prob,
    inference_time: data.inference_time,
    image_count: data.num_images,
    thumbnails
  }
}

function exportTxt() {
  if (!result.value) return
  const text = [
    '阴道镜宫颈癌AI辅助筛查结果',
    `诊断结论：${diagnosisText.value}`,
    `Normal概率：${toPercent(result.value.normal_prob)}`,
    `Abnormal概率：${toPercent(result.value.abnormal_prob)}`,
    `推理耗时：${formatSeconds(result.value.inference_time)}`,
    `上传图片：${result.value.num_images}张`,
    '说明：本结果仅供科研演示与教学参考。'
  ].join('\n')
  const blob = new Blob([text], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `screening_result_${Date.now()}.txt`
  link.click()
  URL.revokeObjectURL(url)
}

function clearCurrentResult() {
  result.value = null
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
  background: #fff;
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

.screening-grid {
  display: grid;
  grid-template-columns: minmax(360px, 440px) 1fr;
  gap: 18px;
}

.image-console {
  overflow: hidden;
  border-radius: 8px;
  background: #0b1622;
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

.diagnosis-console {
  border: 1px solid #e6ebf2;
  border-radius: 8px;
  background: #fff;
}

.empty-result {
  min-height: 360px;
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
  background: #f8fbff;
  padding: 22px;
}

.result-report.abnormal {
  border-left-color: #f9735b;
  background: #fff7f3;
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
  .result-metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .patient-form,
  .result-metrics {
    grid-template-columns: 1fr;
  }
}
</style>
