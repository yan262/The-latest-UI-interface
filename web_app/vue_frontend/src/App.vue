<template>
  <div :class="{ dark: isDark }" class="min-h-screen">
    <section v-if="!isAuthenticated" class="login-page">
      <div class="login-brand">
        <div class="brand-mark">AI</div>
        <h1>阴道镜宫颈癌AI辅助筛查系统</h1>
        <p>Swin-Transformer 多图融合 · 医护工作台 · 系统管理端</p>
      </div>

      <el-card class="login-card" shadow="always">
        <template #header>
          <div>
            <h2>系统登录</h2>
            <p>请选择角色进入对应工作台</p>
          </div>
        </template>

        <el-form :model="loginForm" label-position="top" @submit.prevent>
          <el-form-item label="账号">
            <el-input v-model="loginForm.username" :prefix-icon="User" placeholder="doctor / admin" />
          </el-form-item>
          <el-form-item label="密码">
            <el-input v-model="loginForm.password" :prefix-icon="Lock" placeholder="任意密码用于演示" show-password />
          </el-form-item>
          <el-form-item label="图形验证码">
            <div class="captcha-row">
              <el-input v-model="loginForm.captcha" placeholder="输入 8A5K" />
              <button class="captcha-box" type="button">8A5K</button>
            </div>
          </el-form-item>
          <el-form-item label="登录角色">
            <el-radio-group v-model="loginForm.role">
              <el-radio-button label="doctor">医护用户</el-radio-button>
              <el-radio-button label="admin">系统管理员</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <div class="login-options">
            <el-checkbox v-model="loginForm.agree">同意科研演示使用说明</el-checkbox>
            <el-link type="primary" :underline="false">忘记密码</el-link>
          </div>
          <el-button class="login-button" type="primary" size="large" @click="login">登录系统</el-button>
        </el-form>
      </el-card>
    </section>

    <section v-else class="admin-layout">
      <aside class="sidebar" :class="{ collapsed: sidebarCollapsed }">
        <div class="sidebar-logo">
          <div class="sidebar-mark">AI</div>
          <div v-if="!sidebarCollapsed">
            <strong>ColpoScreen</strong>
            <span>医疗筛查平台</span>
          </div>
        </div>

        <nav class="menu-list">
          <button
            v-for="item in visibleMenus"
            :key="item.key"
            class="menu-item"
            :class="{ active: activePage === item.key }"
            type="button"
            @click="activePage = item.key"
          >
            <el-icon><component :is="item.icon" /></el-icon>
            <span v-if="!sidebarCollapsed">{{ item.label }}</span>
          </button>
        </nav>
      </aside>

      <div class="main-shell">
        <header class="topbar">
          <div class="topbar-left">
            <el-button :icon="Fold" circle @click="sidebarCollapsed = !sidebarCollapsed" />
            <div>
              <h1>{{ pageTitle }}</h1>
              <p>首页 / {{ pageTitle }}</p>
            </div>
          </div>
          <div class="topbar-actions">
            <el-tag :type="modelInfo ? 'success' : 'info'" effect="light">
              {{ modelInfo ? '模型服务在线' : '模型服务待连接' }}
            </el-tag>
            <el-button :icon="isDark ? Sunny : Moon" circle @click="toggleTheme" />
            <el-button :icon="QuestionFilled" circle @click="helpVisible = true" />
            <el-dropdown>
              <button class="user-entry" type="button">
                <el-avatar :size="32">{{ currentRole === 'admin' ? '管' : '医' }}</el-avatar>
                <span>{{ currentRole === 'admin' ? '系统管理员' : '医护用户' }}</span>
              </button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item @click="activePage = 'profile'">个人中心</el-dropdown-item>
                  <el-dropdown-item divided @click="logout">退出登录</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>
        </header>

        <main class="content-area">
          <WorkbenchPage v-if="activePage === 'workbench'" :go-screening="() => (activePage = 'screening')" />
          <ScreeningPage
            v-else-if="activePage === 'screening'"
            :is-dark="isDark"
            :model-info="modelInfo"
            @diagnosed="addRecord"
          />
          <RecordsPage v-else-if="activePage === 'records'" :records="records" />
          <PatientPage v-else-if="activePage === 'patient'" />
          <AdminDashboardPage v-else-if="activePage === 'admin-dashboard'" />
          <UserManagePage v-else-if="activePage === 'admin-user'" />
          <ModelManagePage v-else-if="activePage === 'admin-model'" />
          <LogPage v-else-if="activePage === 'admin-log'" />
          <ProfilePage v-else />
        </main>
      </div>
    </section>

    <el-dialog v-model="helpVisible" title="项目背景说明" width="700px">
      <div class="help-copy">
        <p>本系统用于阴道镜宫颈癌AI辅助筛查科研演示，前端采用医疗后台工作台风格，包含医护端与系统管理端。</p>
        <p>AI筛查核心页接收同一患者 3-4 张阴道镜图像，调用 FastAPI 后端 Swin-Transformer 多图融合模型，返回 Normal / Abnormal 二分类概率。</p>
        <p>系统展示结果仅供科研与教学参考，不能替代专业医生诊断，临床决策应以病理活检等金标准为准。</p>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, defineComponent, h, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import axios from 'axios'
import * as echarts from 'echarts'
import { ElMessage, ElMessageBox } from 'element-plus'
import ScreeningPage from './components/ScreeningPage.vue'
import {
  Close,
  DataAnalysis,
  Delete,
  Document,
  Download,
  Files,
  Fold,
  Histogram,
  House,
  Loading,
  Lock,
  Moon,
  Monitor,
  Operation,
  PieChart,
  QuestionFilled,
  RefreshLeft,
  Setting,
  Sunny,
  UploadFilled,
  User
} from '@element-plus/icons-vue'

const isAuthenticated = ref(localStorage.getItem('cervical-ai-auth') === '1')
const currentRole = ref(localStorage.getItem('cervical-ai-role') || 'doctor')
const activePage = ref(currentRole.value === 'admin' ? 'admin-dashboard' : 'workbench')
const sidebarCollapsed = ref(false)
const helpVisible = ref(false)
const modelInfo = ref(null)
const records = ref([])
const isDark = ref(localStorage.getItem('cervical-ai-theme') === 'dark')

const loginForm = reactive({
  username: 'doctor',
  password: '',
  captcha: '8A5K',
  role: 'doctor',
  agree: true
})

const menus = [
  { key: 'workbench', label: '医护工作台', icon: House, roles: ['doctor', 'admin'] },
  { key: 'screening', label: 'AI智能筛查', icon: DataAnalysis, roles: ['doctor', 'admin'] },
  { key: 'records', label: '我的筛查记录', icon: Document, roles: ['doctor', 'admin'] },
  { key: 'patient', label: '患者档案管理', icon: Files, roles: ['doctor', 'admin'] },
  { key: 'admin-dashboard', label: '管理数据总览', icon: Histogram, roles: ['admin'] },
  { key: 'admin-user', label: '用户管理', icon: User, roles: ['admin'] },
  { key: 'admin-model', label: 'AI模型配置', icon: Monitor, roles: ['admin'] },
  { key: 'admin-log', label: '系统日志', icon: Operation, roles: ['admin'] },
  { key: 'profile', label: '个人中心', icon: Setting, roles: ['doctor', 'admin'] }
]

const visibleMenus = computed(() => menus.filter((item) => item.roles.includes(currentRole.value)))
const pageTitle = computed(() => menus.find((item) => item.key === activePage.value)?.label || '工作台')

onMounted(() => {
  applyTheme()
  loadRecords()
  fetchModelInfo()
})

watch(isDark, applyTheme)

function applyTheme() {
  document.documentElement.classList.toggle('dark', isDark.value)
  localStorage.setItem('cervical-ai-theme', isDark.value ? 'dark' : 'light')
}

function toggleTheme() {
  isDark.value = !isDark.value
}

async function fetchModelInfo() {
  try {
    const { data } = await axios.get('/api/model_info', { timeout: 4000 })
    modelInfo.value = data?.status === 'ok' ? data : null
  } catch {
    modelInfo.value = null
  }
}

function login() {
  if (!loginForm.agree) {
    ElMessage.warning('请先勾选科研演示使用说明')
    return
  }
  currentRole.value = loginForm.role
  activePage.value = loginForm.role === 'admin' ? 'admin-dashboard' : 'workbench'
  isAuthenticated.value = true
  localStorage.setItem('cervical-ai-auth', '1')
  localStorage.setItem('cervical-ai-role', loginForm.role)
}

function logout() {
  isAuthenticated.value = false
  localStorage.removeItem('cervical-ai-auth')
}

function loadRecords() {
  try {
    records.value = JSON.parse(localStorage.getItem('cervical-ai-records') || '[]')
  } catch {
    records.value = []
  }
}

function addRecord(record) {
  records.value = [record, ...records.value].slice(0, 30)
  localStorage.setItem('cervical-ai-records', JSON.stringify(records.value))
}

const StatCard = defineComponent({
  props: { title: String, value: String, accent: String, sub: String },
  setup(props) {
    return () =>
      h('div', { class: 'stat-card', style: { '--accent': props.accent || '#2d8cf0' } }, [
        h('span', props.title),
        h('strong', props.value),
        h('small', props.sub)
      ])
  }
})

const WorkbenchPage = defineComponent({
  props: { goScreening: Function },
  setup(props) {
    return () =>
      h('div', { class: 'page-stack' }, [
        h('section', { class: 'welcome-card' }, [
          h('div', [
            h('p', { class: 'eyebrow' }, 'Medical workstation'),
            h('h2', '医护工作台'),
            h('p', '聚焦高频筛查操作、个人数据概览与近期记录。')
          ]),
          h('button', { class: 'primary-action', onClick: props.goScreening }, '进入AI智能筛查')
        ]),
        h('section', { class: 'stat-grid' }, [
          h(StatCard, { title: '今日筛查人次', value: '18', sub: '较昨日 +12%', accent: '#2d8cf0' }),
          h(StatCard, { title: '异常检出率', value: '21.7%', sub: '近7日均值', accent: '#f9735b' }),
          h(StatCard, { title: '平均推理耗时', value: '0.86s', sub: '模型服务稳定', accent: '#19be6b' }),
          h(StatCard, { title: '待复核记录', value: '6', sub: '建议及时处理', accent: '#ff9900' })
        ]),
        h('section', { class: 'dashboard-grid' }, [
          h('div', { class: 'content-card' }, [
            h('h3', '快捷操作'),
            h('div', { class: 'quick-actions' }, [
              h('button', { onClick: props.goScreening }, '新建AI筛查'),
              h('button', '筛查记录查询'),
              h('button', '患者档案录入')
            ])
          ]),
          h('div', { class: 'content-card' }, [
            h('h3', '系统公告'),
            h('ul', { class: 'notice-list' }, [
              h('li', 'Swin-Transformer 多图融合模型已接入测试环境'),
              h('li', '异常结果建议结合临床信息进行复核'),
              h('li', '演示系统数据保存在浏览器本地')
            ])
          ])
        ])
      ])
  }
})

const LegacyScreeningPage = defineComponent({
  props: { isDark: Boolean, modelInfo: Object },
  emits: ['diagnosed'],
  setup(props, { emit }) {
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

    return {
      Close,
      Delete,
      Download,
      Loading,
      RefreshLeft,
      UploadFilled,
      chartEl,
      clearCurrentResult,
      clearImages,
      diagnosisText,
      errorMessage,
      errorVisible,
      exportTxt,
      fileInput,
      formatSeconds,
      handleDrop,
      handleFileSelect,
      isAbnormal,
      isDragging,
      isInferring,
      maxSizeMb,
      openPreview,
      previewUrl,
      previewVisible,
      removeImage,
      result,
      runDiagnosis,
      selectedImages,
      toPercent
    }
  },
  template: `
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
            <el-button v-if="selectedImages.length" text type="danger" :icon="Delete" @click="clearImages">清空</el-button>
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
            <input ref="fileInput" hidden type="file" accept=".jpg,.jpeg,.png,image/jpeg,image/png" multiple @change="handleFileSelect" />
          </div>

          <div v-if="selectedImages.length" class="film-strip">
            <div v-for="(item, index) in selectedImages" :key="item.id" class="film-card">
              <button type="button" @click="openPreview(index)"><img :src="item.url" :alt="item.file.name" /></button>
              <span>{{ index + 1 }}</span>
              <button class="remove" type="button" @click="removeImage(index)"><el-icon><Close /></el-icon></button>
            </div>
          </div>
        </aside>

        <section class="diagnosis-console">
          <div class="diagnosis-head">
            <div>
              <h3>AI筛查结果</h3>
              <p>Normal / Abnormal 二分类概率与辅助建议</p>
            </div>
            <el-button type="primary" :loading="isInferring" :disabled="!selectedImages.length || isInferring" @click="runDiagnosis">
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
        <div class="preview-stage"><img :src="previewUrl" alt="原图预览" /></div>
      </el-dialog>
      <el-dialog v-model="errorVisible" title="诊断失败" width="460px">
        <p>{{ errorMessage }}</p>
      </el-dialog>
    </div>
  `
})

const RecordsPage = defineComponent({
  props: { records: Array },
  setup(props) {
    return () =>
      h('div', { class: 'page-stack' }, [
        h('section', { class: 'content-card' }, [
          h('h3', '我的筛查记录'),
          h('div', { class: 'filter-row' }, [
            h('input', { placeholder: '患者姓名' }),
            h('input', { placeholder: '病历号' }),
            h('select', [h('option', '全部结果'), h('option', 'Normal'), h('option', 'Abnormal')])
          ]),
          h(
            'div',
            { class: 'record-table' },
            (props.records?.length ? props.records : demoRecords).map((record) =>
              h('article', { class: ['record-row', record.prediction === 1 ? 'abnormal' : 'normal'] }, [
                h('div', [h('strong', record.patient_name || '演示患者'), h('span', record.medical_no || 'P000001')]),
                h('div', record.prediction === 1 ? 'Abnormal' : 'Normal'),
                h('div', `${toPercentPlain(record.normal_prob)} / ${toPercentPlain(record.abnormal_prob)}`),
                h('div', record.created_at || '2026/07/15 14:00'),
                h('button', '查看详情')
              ])
            )
          )
        ])
      ])
  }
})

const PatientPage = () =>
  h('div', { class: 'page-stack' }, [
    h('section', { class: 'content-card patient-hero' }, [
      h('div', [
        h('h3', '患者档案管理'),
        h('p', '支持患者基础信息增删改查、病历号搜索、历史筛查追踪与批量导入。')
      ]),
      h('button', { class: 'primary-action' }, '新增患者档案')
    ]),
    h('section', { class: 'patient-grid' }, [
      h('div', { class: 'content-card' }, [
        h('h3', '患者检索'),
        h('div', { class: 'filter-row patient-filter' }, [
          h('input', { placeholder: '患者姓名' }),
          h('input', { placeholder: '病历号' }),
          h('select', [h('option', '全部随访状态'), h('option', '待复查'), h('option', '已完成')])
        ]),
        h('div', { class: 'patient-list' }, demoPatients.map((patient) =>
          h('article', { class: 'patient-row' }, [
            h('div', [h('strong', patient.name), h('span', `${patient.age}岁 · ${patient.no}`)]),
            h('div', [h('small', '最近筛查'), h('span', patient.last)]),
            h('div', [h('small', '最近结果'), h('b', { class: patient.risk === 'Abnormal' ? 'danger-text' : 'safe-text' }, patient.risk)]),
            h('button', '查看档案')
          ])
        ))
      ]),
      h('div', { class: 'content-card' }, [
        h('h3', '随访提醒'),
        h('ul', { class: 'timeline-list' }, [
          h('li', [h('strong', '演示患者A'), h('span', '异常结果待复核，建议 7 日内完成活检确认')]),
          h('li', [h('strong', '演示患者C'), h('span', 'HPV 阳性，建议补充 TCT 初筛信息')]),
          h('li', [h('strong', '演示患者D'), h('span', '常规复查提醒，距上次筛查 180 天')])
        ])
      ])
    ])
  ])

const AdminDashboardPage = () =>
  h('div', { class: 'page-stack' }, [
    h('section', { class: 'stat-grid' }, [
      h(StatCard, { title: '总筛查量', value: '1,856', sub: '全系统累计', accent: '#2d8cf0' }),
      h(StatCard, { title: '用户总数', value: '42', sub: '医护与管理员', accent: '#19be6b' }),
      h(StatCard, { title: '整体异常率', value: '24.8%', sub: '科研统计口径', accent: '#f9735b' }),
      h(StatCard, { title: '模型成功率', value: '99.2%', sub: '近30日调用', accent: '#7c3aed' })
    ]),
    h('section', { class: 'content-card' }, [h('h3', '系统运行状态'), h('p', '模型服务、存储占用、近期活跃用户与调用统计在此汇总。')])
  ])

const UserManagePage = () =>
  h('section', { class: 'content-card' }, [
    h('h3', '用户管理'),
    h('p', '账号列表、角色分配、启用/禁用、密码重置等 RBAC 管理功能占位。'),
    h('div', { class: 'placeholder-table' }, ['账号', '姓名', '角色', '状态', '操作'].map((item) => h('span', item)))
  ])

const ModelManagePage = () =>
  h('section', { class: 'content-card' }, [
    h('h3', 'AI模型配置'),
    h('p', '模型版本管理、异常判定阈值调整、调用统计、版本说明等功能占位。'),
    h('div', { class: 'model-config' }, [
      h('label', '当前模型：Swin-T + Attention Multi-Instance Fusion'),
      h('label', '异常阈值：0.50'),
      h('label', '输入图像数量：3-4张')
    ])
  ])

const LogPage = () =>
  h('section', { class: 'content-card' }, [
    h('h3', '系统日志'),
    h('p', '登录日志、操作日志、筛查调用留痕与合规审计记录占位。'),
    h('div', { class: 'placeholder-table' }, ['时间', '用户', 'IP地址', '操作类型', '状态'].map((item) => h('span', item)))
  ])

const ProfilePage = () =>
  h('section', { class: 'content-card' }, [h('h3', '个人中心'), h('p', '查看个人信息、修改密码、退出登录入口。')])

const demoRecords = [
  { patient_name: '演示患者A', medical_no: 'P230101', prediction: 1, normal_prob: 0.18, abnormal_prob: 0.82, created_at: '2026/07/15 10:12' },
  { patient_name: '演示患者B', medical_no: 'P230102', prediction: 0, normal_prob: 0.78, abnormal_prob: 0.22, created_at: '2026/07/15 09:36' }
]

const demoPatients = [
  { name: '演示患者A', age: 46, no: 'P230101', last: '2026/07/15', risk: 'Abnormal' },
  { name: '演示患者B', age: 39, no: 'P230102', last: '2026/07/15', risk: 'Normal' },
  { name: '演示患者C', age: 52, no: 'P230103', last: '2026/07/14', risk: '待筛查' },
  { name: '演示患者D', age: 33, no: 'P230104', last: '2026/07/12', risk: 'Normal' }
]

function toPercentPlain(value) {
  return `${(Number(value || 0) * 100).toFixed(1)}%`
}
</script>

<style>
.login-page {
  min-height: 100vh;
  display: grid;
  grid-template-columns: minmax(360px, 1fr) 440px;
  gap: 48px;
  align-items: center;
  padding: 56px clamp(28px, 7vw, 110px);
  background:
    linear-gradient(120deg, rgba(23, 35, 61, 0.86), rgba(45, 140, 240, 0.55)),
    linear-gradient(180deg, #eef8ff, #ffffff);
}

.login-brand {
  color: #ffffff;
}

.brand-mark,
.sidebar-mark {
  display: grid;
  place-items: center;
  border-radius: 10px;
  background: #2d8cf0;
  color: #fff;
  font-weight: 800;
}

.brand-mark {
  width: 72px;
  height: 72px;
  margin-bottom: 28px;
  font-size: 24px;
}

.login-brand h1 {
  max-width: 680px;
  font-size: clamp(34px, 5vw, 56px);
  font-weight: 800;
  line-height: 1.12;
}

.login-brand p {
  margin-top: 18px;
  font-size: 18px;
  opacity: 0.9;
}

.login-card {
  border: 0;
  border-radius: 12px;
}

.login-card h2 {
  font-size: 22px;
  font-weight: 800;
}

.login-card p {
  margin-top: 4px;
  color: #718096;
}

.captcha-row {
  display: grid;
  grid-template-columns: 1fr 106px;
  gap: 10px;
  width: 100%;
}

.captcha-box {
  border: 1px solid #d7e4f2;
  border-radius: 6px;
  background: repeating-linear-gradient(135deg, #eef8ff, #eef8ff 8px, #dceffa 8px, #dceffa 16px);
  color: #17233d;
  font-weight: 800;
  letter-spacing: 3px;
}

.login-options {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 18px;
}

.login-button {
  width: 100%;
}

.admin-layout {
  min-height: 100vh;
  display: grid;
  grid-template-columns: auto 1fr;
  background: #f5f7fa;
}

.sidebar {
  width: 236px;
  background: #17233d;
  color: #b7c4d8;
  transition: width 0.18s ease;
}

.sidebar.collapsed {
  width: 72px;
}

.sidebar-logo {
  height: 68px;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 0 18px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}

.sidebar-mark {
  width: 36px;
  height: 36px;
  flex: 0 0 auto;
}

.sidebar-logo strong,
.sidebar-logo span {
  display: block;
}

.sidebar-logo strong {
  color: #fff;
}

.sidebar-logo span {
  margin-top: 2px;
  font-size: 12px;
}

.menu-list {
  padding: 12px 10px;
}

.menu-item {
  width: 100%;
  min-height: 42px;
  display: flex;
  align-items: center;
  gap: 12px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: #b7c4d8;
  padding: 0 12px;
  text-align: left;
  cursor: pointer;
}

.menu-item:hover,
.menu-item.active {
  background: #2d8cf0;
  color: #fff;
}

.main-shell {
  min-width: 0;
  display: grid;
  grid-template-rows: 68px 1fr;
}

.topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  padding: 0 24px;
  border-bottom: 1px solid #e6ebf2;
  background: #fff;
}

.topbar-left,
.topbar-actions,
.user-entry {
  display: flex;
  align-items: center;
  gap: 12px;
}

.topbar h1 {
  font-size: 18px;
  font-weight: 800;
  color: #17233d;
}

.topbar p {
  margin-top: 3px;
  font-size: 12px;
  color: #8a97a8;
}

.user-entry {
  border: 0;
  background: transparent;
  color: #17233d;
  cursor: pointer;
}

.content-area {
  padding: 20px;
  overflow: auto;
}

.page-stack {
  display: grid;
  gap: 18px;
  width: 100%;
  max-width: 1480px;
}

.welcome-card,
.content-card,
.stat-card {
  border: 1px solid #e6ebf2;
  border-radius: 8px;
  background: #fff;
  box-shadow: 0 2px 8px rgba(23, 35, 61, 0.04);
}

.welcome-card {
  display: flex;
  justify-content: space-between;
  gap: 20px;
  align-items: center;
  padding: 24px;
  min-height: 132px;
  background:
    linear-gradient(105deg, rgba(45, 140, 240, 0.08), rgba(255, 255, 255, 0) 58%),
    #fff;
}

.eyebrow {
  color: #2d8cf0;
  font-size: 12px;
  font-weight: 800;
  text-transform: uppercase;
}

.welcome-card h2,
.content-card h3 {
  font-size: 22px;
  font-weight: 800;
  color: #17233d;
}

.welcome-card p,
.content-card p {
  margin-top: 8px;
  color: #718096;
}

.primary-action,
.quick-actions button,
.record-row button {
  border: 0;
  border-radius: 6px;
  background: #2d8cf0;
  color: #fff;
  padding: 10px 16px;
  cursor: pointer;
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.stat-card {
  border-top: 3px solid var(--accent);
  padding: 18px;
}

.stat-card span,
.stat-card small {
  display: block;
  color: #718096;
}

.stat-card strong {
  display: block;
  margin: 8px 0 6px;
  font-size: 28px;
  color: #17233d;
}

.dashboard-grid,
.screening-grid {
  display: grid;
  grid-template-columns: minmax(360px, 440px) 1fr;
  gap: 18px;
}

.dashboard-grid {
  grid-template-columns: 1.15fr 0.85fr;
}

.content-card {
  padding: 20px;
}

.quick-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 16px;
}

.quick-actions button {
  min-width: 136px;
}

.notice-list {
  margin-top: 12px;
  color: #4b5b70;
  line-height: 2;
}

.screening-page {
  display: grid;
  gap: 18px;
}

.patient-form {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 12px;
  margin-top: 14px;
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
  justify-content: space-between;
  align-items: center;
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

.film-card img {
  width: 100%;
  height: 132px;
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

.filter-row {
  display: grid;
  grid-template-columns: 180px 180px 160px;
  gap: 10px;
  margin: 16px 0;
}

.filter-row input,
.filter-row select {
  height: 34px;
  border: 1px solid #d9e2ec;
  border-radius: 6px;
  padding: 0 10px;
}

.record-table {
  display: grid;
  gap: 10px;
  width: 100%;
}

.record-row {
  display: grid;
  grid-template-columns: minmax(180px, 1.5fr) 120px 180px 180px 100px;
  align-items: center;
  gap: 12px;
  border-left: 4px solid #2d8cf0;
  border-radius: 6px;
  background: #f8fbff;
  padding: 12px;
}

.patient-hero {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
}

.patient-grid {
  display: grid;
  grid-template-columns: minmax(560px, 1.45fr) minmax(320px, 0.8fr);
  gap: 18px;
}

.patient-filter {
  grid-template-columns: minmax(140px, 180px) minmax(140px, 180px) minmax(160px, 200px);
}

.patient-list {
  display: grid;
  gap: 10px;
}

.patient-row {
  display: grid;
  grid-template-columns: minmax(180px, 1.4fr) 150px 130px 100px;
  align-items: center;
  gap: 12px;
  border: 1px solid #e6ebf2;
  border-radius: 8px;
  background: #f8fbff;
  padding: 12px;
}

.patient-row strong,
.patient-row span,
.patient-row small,
.patient-row b {
  display: block;
}

.patient-row span,
.patient-row small {
  color: #718096;
}

.patient-row button {
  border: 1px solid #c9dcf0;
  border-radius: 6px;
  background: #fff;
  color: #2d8cf0;
  padding: 8px 10px;
  cursor: pointer;
}

.safe-text {
  color: #19be6b;
}

.danger-text {
  color: #f9735b;
}

.timeline-list {
  display: grid;
  gap: 12px;
  margin-top: 16px;
}

.timeline-list li {
  list-style: none;
  border-left: 3px solid #2d8cf0;
  border-radius: 6px;
  background: #f8fbff;
  padding: 12px 14px;
}

.timeline-list strong,
.timeline-list span {
  display: block;
}

.timeline-list span {
  margin-top: 5px;
  color: #718096;
  line-height: 1.6;
}

.record-row.abnormal {
  border-left-color: #f9735b;
}

.record-row span {
  display: block;
  margin-top: 4px;
  color: #718096;
  font-size: 12px;
}

.placeholder-table,
.model-config {
  display: grid;
  gap: 10px;
  margin-top: 16px;
}

.placeholder-table {
  grid-template-columns: repeat(5, 1fr);
}

.placeholder-table span,
.model-config label {
  border: 1px solid #e6ebf2;
  border-radius: 6px;
  background: #f8fbff;
  padding: 12px;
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

.help-copy {
  color: #4b5b70;
  line-height: 1.9;
}

.loading-spin {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.dark .admin-layout {
  background: #0d1622;
}

.dark .topbar,
.dark .content-card,
.dark .welcome-card,
.dark .stat-card,
.dark .diagnosis-console {
  border-color: #25364a;
  background: #142131;
  color: #e5eef7;
}

.dark .topbar h1,
.dark .welcome-card h2,
.dark .content-card h3,
.dark .stat-card strong,
.dark .result-report h2,
.dark .result-metrics strong {
  color: #f8fbff;
}

.dark .result-report,
.dark .result-metrics div,
.dark .chart-box,
.dark .placeholder-table span,
.dark .model-config label,
.dark .patient-row,
.dark .timeline-list li {
  border-color: #25364a;
  background: #17283a;
}

@media (max-width: 1100px) {
  .login-page,
  .screening-grid,
  .dashboard-grid,
  .result-report,
  .patient-grid {
    grid-template-columns: 1fr;
  }

  .stat-grid,
  .patient-form,
  .result-metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .sidebar {
    width: 72px;
  }

  .sidebar-logo div:not(.sidebar-mark),
  .menu-item span {
    display: none;
  }

  .topbar {
    align-items: flex-start;
    height: auto;
    flex-direction: column;
    padding: 14px;
  }

  .stat-grid,
  .patient-form,
  .result-metrics,
  .filter-row,
  .record-row,
  .patient-row,
  .placeholder-table {
    grid-template-columns: 1fr;
  }

  .patient-hero,
  .welcome-card {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
