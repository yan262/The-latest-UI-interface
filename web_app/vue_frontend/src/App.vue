<template>
  <div class="app-root" :class="{ dark: isDark }">
    <LoginView v-if="!session.authenticated" :users="users" @login="handleLogin" />

    <section v-else class="admin-layout">
      <AppSidebar
        :active-page="activePage"
        :collapsed="sidebarCollapsed"
        :items="menuItems"
        :role="session.role"
        @navigate="navigate"
      />

      <div class="main-shell">
        <AppTopbar
          :collapsed="sidebarCollapsed"
          :is-dark="isDark"
          :model-health="modelInfo"
          :model-online="Boolean(modelInfo)"
          :page-title="pageTitle"
          :profile="profile"
          :role="session.role"
          @logout="handleLogout"
          @navigate="navigate"
          @show-help="helpVisible = true"
          @toggle-sidebar="sidebarCollapsed = !sidebarCollapsed"
          @toggle-theme="toggleTheme"
        />

        <main class="content-area">
          <ScreeningPage
            v-if="activePage === 'screening'"
            :is-dark="isDark"
            :model-info="modelInfo"
            :patients="patients"
            :screening-prefill="screeningPrefill"
            :save-diagnosis="store.saveDiagnosis"
            :clear-screening-prefill="store.clearScreeningPrefill"
          />
          <WorkbenchView
            v-else-if="activePage === 'workbench'"
            :records="records"
            :patients="patients"
            @open-screening="navigate('screening')"
            @open-records="navigate('records')"
            @open-patients="navigate('patient')"
          />
          <RecordsView
            v-else-if="activePage === 'records'"
            :records="records"
            :delete-record="store.deleteRecord"
            :clear-records="store.clearRecords"
            @open-screening="navigate('screening')"
          />
          <PatientsView
            v-else-if="activePage === 'patient'"
            :patients="patients"
            :records="records"
            :save-patient="store.savePatient"
            :delete-patient="store.deletePatient"
            @start-screening="handleStartScreening"
          />
          <AdminDashboardView
            v-else-if="activePage === 'admin-dashboard'"
            :records="records"
            :users="users"
            :patients="patients"
            :logs="logs"
            :model-settings="modelSettings"
            :model-health="modelInfo"
          />
          <UserManagementView
            v-else-if="activePage === 'admin-user'"
            :users="users"
            :session="session"
            :save-user="store.saveUser"
            :toggle-user="store.toggleUser"
            :add-log="store.addLog"
          />
          <ModelSettingsView
            v-else-if="activePage === 'admin-model'"
            :model-settings="modelSettings"
            :model-health="modelInfo"
            :save-model-settings="store.saveModelSettings"
          />
          <AuditLogsView
            v-else-if="activePage === 'admin-log'"
            :logs="logs"
          />
          <ProfileView
            v-else-if="activePage === 'profile'"
            :session="session"
            :profile="profile"
            :is-dark="isDark"
            :save-profile="store.saveProfile"
            @toggle-theme="toggleTheme"
          />
          <PlaceholderView v-else :page-key="activePage" :title="pageTitle" />
        </main>
      </div>
    </section>

    <el-dialog v-model="helpVisible" title="项目背景说明" width="min(700px, calc(100vw - 32px))">
      <div class="help-copy">
        <p>本系统用于阴道镜宫颈癌 AI 辅助筛查科研演示，包含医护工作台与系统管理入口。</p>
        <p>筛查结果仅供科研与教学参考，不能替代专业医生诊断；临床决策应以病理活检等金标准为准。</p>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import axios from 'axios'
import { DataAnalysis, Document, Files, Histogram, House, Monitor, Operation, Setting, User } from '@element-plus/icons-vue'
import AppSidebar from './components/AppSidebar.vue'
import AppTopbar from './components/AppTopbar.vue'
import ScreeningPage from './components/ScreeningPage.vue'
import { useAppStore } from './composables/useAppStore'
import LoginView from './views/LoginView.vue'
import AdminDashboardView from './views/AdminDashboardView.vue'
import AuditLogsView from './views/AuditLogsView.vue'
import ModelSettingsView from './views/ModelSettingsView.vue'
import PlaceholderView from './views/PlaceholderView.vue'
import PatientsView from './views/PatientsView.vue'
import ProfileView from './views/ProfileView.vue'
import RecordsView from './views/RecordsView.vue'
import UserManagementView from './views/UserManagementView.vue'
import WorkbenchView from './views/WorkbenchView.vue'

const LAST_PAGE_STORAGE_KEY = 'colposcreen:last-page'

const menuItems = [
  { key: 'workbench', label: '医护工作台', icon: House, roles: ['doctor', 'admin'] },
  { key: 'screening', label: 'AI 智能筛查', icon: DataAnalysis, roles: ['doctor', 'admin'] },
  { key: 'records', label: '我的筛查记录', icon: Document, roles: ['doctor', 'admin'] },
  { key: 'patient', label: '患者档案管理', icon: Files, roles: ['doctor', 'admin'] },
  { key: 'admin-dashboard', label: '管理数据总览', icon: Histogram, roles: ['admin'] },
  { key: 'admin-user', label: '用户管理', icon: User, roles: ['admin'] },
  { key: 'admin-model', label: 'AI 模型配置', icon: Monitor, roles: ['admin'] },
  { key: 'admin-log', label: '系统日志', icon: Operation, roles: ['admin'] },
  { key: 'profile', label: '个人中心', icon: Setting, roles: ['doctor', 'admin'] }
]

const store = useAppStore()
const { logs, modelSettings, patients, profile, records, screeningPrefill, session, users } = store
const isDark = ref(localStorage.getItem('colposcreen:theme') === 'dark')
const sidebarCollapsed = ref(false)
const helpVisible = ref(false)
const modelInfo = ref(null)
const activePage = ref(resolvePage(localStorage.getItem(LAST_PAGE_STORAGE_KEY), session.value.role))

const pageTitle = computed(() => menuItems.find((item) => item.key === activePage.value)?.label ?? '医护工作台')

onMounted(() => {
  applyTheme()
  fetchModelInfo()
})

watch(isDark, applyTheme)

function defaultPage(role) {
  return role === 'admin' ? 'admin-dashboard' : 'workbench'
}

function resolvePage(pageKey, role) {
  const item = menuItems.find((menuItem) => menuItem.key === pageKey)
  return item?.roles.includes(role) ? pageKey : defaultPage(role)
}

function navigate(pageKey) {
  activePage.value = resolvePage(pageKey, session.value.role)
  localStorage.setItem(LAST_PAGE_STORAGE_KEY, activePage.value)
}

function handleStartScreening(patient) {
  store.setScreeningPrefill(patient)
  navigate('screening')
}

function handleLogin(credentials) {
  store.login(credentials)
  activePage.value = resolvePage(localStorage.getItem(LAST_PAGE_STORAGE_KEY), credentials.role)
}

function handleLogout() {
  store.logout()
  activePage.value = defaultPage('doctor')
}

function applyTheme() {
  document.documentElement.classList.toggle('dark', isDark.value)
  localStorage.setItem('colposcreen:theme', isDark.value ? 'dark' : 'light')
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
</script>
