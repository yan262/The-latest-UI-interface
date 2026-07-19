<template>
  <div class="patients-view">
    <section class="patients-heading">
      <div><p>患者档案</p><h2>患者文件管理</h2></div>
      <el-button type="primary" :icon="Plus" @click="openCreate">新建患者</el-button>
    </section>

    <section class="patients-panel">
      <div class="filter-bar">
        <el-input v-model="filters.keyword" clearable placeholder="患者姓名或病历号" :prefix-icon="Search" />
        <el-select v-model="filters.status" aria-label="随访状态">
          <el-option label="全部状态" value="all" />
          <el-option label="待随访" value="pending" />
          <el-option label="已预约" value="scheduled" />
          <el-option label="已完成" value="completed" />
        </el-select>
        <el-button :icon="RefreshLeft" @click="resetFilters">重置</el-button>
      </div>

      <template v-if="patients.length">
        <div class="table-meta"><span>共 {{ filteredPatients.length }} 位患者</span><span v-if="!filteredPatients.length">没有匹配当前筛选条件的患者</span></div>
        <el-table v-if="filteredPatients.length" :data="pagePatients" size="small" class="patients-table" @row-click="openDetail">
          <el-table-column label="患者" min-width="128"><template #default="{ row }"><strong>{{ row.name || '-' }}</strong></template></el-table-column>
          <el-table-column prop="medicalNo" label="病历号" min-width="128" />
          <el-table-column label="年龄" width="76"><template #default="{ row }">{{ row.age ?? '-' }}</template></el-table-column>
          <el-table-column label="联系电话" min-width="128"><template #default="{ row }">{{ row.phone || '-' }}</template></el-table-column>
          <el-table-column label="随访状态" width="106"><template #default="{ row }"><el-tag size="small" :type="statusType(row.followUpStatus)">{{ statusLabel(row.followUpStatus) }}</el-tag></template></el-table-column>
          <el-table-column label="筛查记录" width="96"><template #default="{ row }">{{ recordCount(row.id) }}</template></el-table-column>
          <el-table-column label="操作" width="252" fixed="right" align="center">
            <template #default="{ row }">
              <div class="patient-row-actions" aria-label="患者档案操作">
                <el-button text type="primary" @click.stop="startScreening(row)">筛查</el-button>
                <el-button text @click.stop="openDetail(row)">详情</el-button>
                <el-button text @click.stop="openEdit(row)">编辑</el-button>
                <el-button text type="danger" @click.stop="confirmDelete(row)">删除</el-button>
              </div>
            </template>
          </el-table-column>
        </el-table>
        <el-empty v-else :image-size="72" description="没有匹配当前筛选条件的患者" />
        <div v-if="filteredPatients.length" class="pagination-row"><span>第 {{ currentPage }} / {{ totalPages }} 页</span><el-pagination v-model:current-page="currentPage" :page-size="pageSize" :total="filteredPatients.length" layout="prev, pager, next" background /></div>
      </template>
      <el-empty v-else :image-size="88" description="尚无患者档案"><el-button type="primary" @click="openCreate">新建首份档案</el-button></el-empty>
    </section>

    <PatientFormDialog v-model="formVisible" :patient="editingPatient" :patients="patients" :save-patient="savePatient" @saved="handleSaved" />
    <PatientDetailDrawer v-model="drawerVisible" :patient="selectedPatient" :records="records" />
  </div>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, RefreshLeft, Search } from '@element-plus/icons-vue'
import PatientDetailDrawer from '../components/PatientDetailDrawer.vue'
import PatientFormDialog from '../components/PatientFormDialog.vue'
import { filterPatients, normalizePatientFilters } from '../domain/patients'

const props = defineProps({
  patients: { type: Array, default: () => [] },
  records: { type: Array, default: () => [] },
  savePatient: { type: Function, required: true },
  deletePatient: { type: Function, required: true }
})
const emit = defineEmits(['start-screening'])
const pageSize = 10
const currentPage = ref(1)
const formVisible = ref(false)
const drawerVisible = ref(false)
const editingPatient = ref(null)
const selectedPatientId = ref(null)
const filters = reactive({ keyword: '', status: 'all' })
const normalizedFilters = computed(() => normalizePatientFilters(filters))
const filteredPatients = computed(() => filterPatients(props.patients, normalizedFilters.value))
const totalPages = computed(() => Math.max(1, Math.ceil(filteredPatients.value.length / pageSize)))
const pagePatients = computed(() => filteredPatients.value.slice((currentPage.value - 1) * pageSize, currentPage.value * pageSize))
const selectedPatient = computed(() => props.patients.find((patient) => patient.id === selectedPatientId.value) ?? null)

watch(() => [filters.keyword, filters.status], () => { currentPage.value = 1 })
watch([totalPages, () => props.patients.length], () => {
  if (currentPage.value > totalPages.value) currentPage.value = totalPages.value
}, { immediate: true })

function resetFilters() {
  filters.keyword = ''
  filters.status = 'all'
}

function statusLabel(status) {
  return ({ pending: '待随访', scheduled: '已预约', completed: '已完成' })[status] ?? '未设置'
}

function statusType(status) {
  return ({ pending: 'warning', scheduled: 'primary', completed: 'success' })[status] ?? 'info'
}

function recordCount(patientId) {
  return props.records.filter((record) => record.patientId === patientId).length
}

function openCreate() {
  editingPatient.value = null
  formVisible.value = true
}

function openEdit(patient) {
  editingPatient.value = patient
  formVisible.value = true
}

function openDetail(patient) {
  selectedPatientId.value = patient.id
  drawerVisible.value = true
}

function handleSaved(patient) {
  selectedPatientId.value = patient.id
}

function startScreening(patient) {
  emit('start-screening', patient)
}

async function confirmDelete(patient) {
  try {
    await ElMessageBox.confirm(`确定删除 ${patient.name || '该患者'} 的档案吗？历史筛查记录将保留其快照。`, '确认删除', {
      type: 'warning',
      confirmButtonText: '删除档案',
      cancelButtonText: '取消'
    })
    const removed = props.deletePatient(patient.id)
    if (!removed) throw new Error('未找到需要删除的患者档案')
    if (selectedPatientId.value === patient.id) {
      selectedPatientId.value = null
      drawerVisible.value = false
    }
    ElMessage.success('患者档案已删除，历史筛查记录已保留')
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(error.message || '删除患者档案失败')
  }
}
</script>

<style scoped>
.patients-view { width: 100%; max-width: none; margin: 0; display: grid; gap: 18px; }.patients-heading { display: flex; align-items: center; justify-content: space-between; gap: 16px; }.patients-heading p { margin: 0; color: #2d8cf0; font-size: 13px; font-weight: 800; }.patients-heading h2 { margin: 4px 0 0; color: #17233d; font-size: 26px; font-weight: 800; }
.patients-panel { min-width: 0; border: 1px solid #e0eaf2; border-radius: 8px; background: #fff; box-shadow: 0 2px 8px rgba(23, 35, 61, .04); }.filter-bar, .pagination-row { display: flex; align-items: center; gap: 10px; }.filter-bar { flex-wrap: wrap; padding: 14px; border-bottom: 1px solid #e6edf3; }.filter-bar :deep(.el-input) { width: 238px; }.filter-bar :deep(.el-select) { width: 138px; }.table-meta { display: flex; justify-content: space-between; gap: 12px; padding: 12px 14px 0; color: #718096; font-size: 12px; }.patients-table { margin-top: 8px; }.patients-table :deep(.el-table__row) { cursor: pointer; }.patient-row-actions { display: inline-flex; align-items: center; justify-content: center; gap: 6px; white-space: nowrap; }.patient-row-actions :deep(.el-button) { margin-left: 0; padding: 0 3px; }.patients-table strong { color: #24364b; }.pagination-row { justify-content: space-between; padding: 14px; color: #718096; font-size: 12px; }.patients-panel :deep(.el-empty) { padding: 44px 0; }
:global(.dark) .patients-heading h2, :global(.dark) .patients-table strong { color: #f4f8fc; }:global(.dark) .patients-panel { border-color: #2a4056; background: #142131; }:global(.dark) .filter-bar { border-color: #27394f; }
@media (max-width: 720px) { .patients-heading { align-items: flex-start; flex-direction: column; }.filter-bar { align-items: stretch; }.filter-bar :deep(.el-input), .filter-bar :deep(.el-select) { width: 100%; }.pagination-row { align-items: flex-start; flex-direction: column; } }
</style>
