<template>
  <div class="records-view">
    <section class="records-heading">
      <div><p>筛查记录</p><h2>筛查历史管理</h2></div>
      <div class="records-actions">
        <el-button :icon="DataAnalysis" type="primary" @click="emit('open-screening')">开始筛查</el-button>
        <el-button :icon="Delete" type="danger" plain :disabled="!records.length" @click="confirmClear">清空历史</el-button>
      </div>
    </section>

    <section class="records-panel">
      <div class="filter-bar">
        <el-input v-model="filters.keyword" clearable placeholder="患者姓名或病历号" :prefix-icon="Search" />
        <el-select v-model="filters.result" aria-label="筛查结果">
          <el-option label="全部结果" value="all" /><el-option label="Normal" value="normal" /><el-option label="Abnormal" value="abnormal" />
        </el-select>
        <el-date-picker v-model="filters.dates" type="daterange" value-format="YYYY-MM-DD" range-separator="至" start-placeholder="开始日期" end-placeholder="结束日期" />
        <el-button :icon="RefreshLeft" @click="resetFilters">重置</el-button>
      </div>

      <template v-if="records.length">
        <div class="table-meta"><span>共 {{ filteredRecords.length }} 条记录</span><span v-if="!filteredRecords.length">没有匹配当前筛选条件的记录</span></div>
        <el-table :data="pageRecords" size="small" class="records-table" @row-click="openRecord">
          <el-table-column label="患者" min-width="120"><template #default="{ row }"><strong>{{ row.patientName || '-' }}</strong></template></el-table-column>
          <el-table-column prop="medicalNo" label="病历号" min-width="132" />
          <el-table-column label="结果" width="118"><template #default="{ row }"><el-tag size="small" :type="isAbnormal(row) ? 'danger' : 'primary'">{{ isAbnormal(row) ? 'Abnormal' : 'Normal' }}</el-tag></template></el-table-column>
          <el-table-column label="Abnormal 概率" min-width="126"><template #default="{ row }">{{ percent(row.abnormalProb) }}</template></el-table-column>
          <el-table-column label="推理耗时" min-width="106"><template #default="{ row }">{{ seconds(row.inferenceTime) }}</template></el-table-column>
          <el-table-column label="诊断时间" min-width="164"><template #default="{ row }">{{ formatDate(row.createdAt) }}</template></el-table-column>
          <el-table-column label="操作" width="156" fixed="right" align="center">
            <template #default="{ row }">
              <div class="record-row-actions" aria-label="筛查记录操作">
                <el-button text type="primary" @click.stop="openRecord(row)">详情</el-button>
                <el-button text type="danger" @click.stop="confirmDelete(row)">删除</el-button>
              </div>
            </template>
          </el-table-column>
        </el-table>
        <div class="pagination-row"><span>第 {{ currentPage }} / {{ totalPages }} 页</span><el-pagination v-model:current-page="currentPage" :page-size="pageSize" :total="filteredRecords.length" layout="prev, pager, next" background /></div>
      </template>
      <el-empty v-else :image-size="88" description="尚无筛查历史记录"><el-button type="primary" @click="emit('open-screening')">开始首例筛查</el-button></el-empty>
    </section>

    <RecordDetailDrawer v-model="drawerVisible" :record="selectedRecord" @export="exportRecord" @delete="confirmDelete" />
  </div>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { DataAnalysis, Delete, RefreshLeft, Search } from '@element-plus/icons-vue'
import RecordDetailDrawer from '../components/RecordDetailDrawer.vue'
import { filterRecords, normalizeRecordFilters } from '../domain/statistics'

const props = defineProps({
  records: { type: Array, default: () => [] },
  deleteRecord: { type: Function, required: true },
  clearRecords: { type: Function, required: true }
})
const emit = defineEmits(['open-screening'])
const pageSize = 10
const currentPage = ref(1)
const drawerVisible = ref(false)
const selectedRecord = ref(null)
const filters = reactive({ keyword: '', result: 'all', dates: [] })
const normalizedFilters = computed(() => normalizeRecordFilters(filters))
const filteredRecords = computed(() => filterRecords(props.records, normalizedFilters.value))
const totalPages = computed(() => Math.max(1, Math.ceil(filteredRecords.value.length / pageSize)))
const pageRecords = computed(() => filteredRecords.value.slice((currentPage.value - 1) * pageSize, currentPage.value * pageSize))

watch(() => [filters.keyword, filters.result, ...(normalizedFilters.value.dates ?? [])], () => { currentPage.value = 1 })
watch([totalPages, () => props.records.length], () => { if (currentPage.value > totalPages.value) currentPage.value = totalPages.value }, { immediate: true })

function resetFilters() { filters.keyword = ''; filters.result = 'all'; filters.dates = [] }
function isAbnormal(record) { return Number(record?.prediction) === 1 || record?.predictionLabel === 'Abnormal' }
function percent(value) { return `${(Number(value || 0) * 100).toFixed(2)}%` }
function seconds(value) { return `${Number(value || 0).toFixed(3)} s` }
function formatDate(value) { const date = new Date(value); return Number.isNaN(date.getTime()) ? '-' : date.toLocaleString('zh-CN', { hour12: false }) }
function openRecord(record) { selectedRecord.value = record; drawerVisible.value = true }

async function confirmDelete(record) {
  if (!record) return
  try {
    await ElMessageBox.confirm(`确定删除 ${record.patientName || '该患者'} 的筛查记录吗？`, '确认删除', { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' })
    const removed = props.deleteRecord(record.id)
    if (!removed) throw new Error('未找到需要删除的记录')
    if (selectedRecord.value?.id === record.id) drawerVisible.value = false
    ElMessage.success('筛查记录已删除')
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(error.message || '删除筛查记录失败')
  }
}

async function confirmClear() {
  try {
    await ElMessageBox.confirm('确定清空全部筛查历史吗？此操作无法撤销。', '确认清空', { type: 'warning', confirmButtonText: '清空历史', cancelButtonText: '取消' })
    props.clearRecords()
    drawerVisible.value = false
    selectedRecord.value = null
    ElMessage.success('筛查历史已清空')
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(error.message || '清空筛查历史失败')
  }
}

function exportRecord(record) {
  if (!record) return
  const snapshot = record.patientSnapshot ?? {}
  const text = [
    '阴道镜宫颈癌 AI 辅助筛查结果',
    `患者姓名：${record.patientName || snapshot.name || '-'}`,
    `病历号：${record.medicalNo || snapshot.medicalNo || '-'}`,
    `诊断结论：${isAbnormal(record) ? '宫颈异常' : '宫颈正常'}`,
    `Normal 概率：${percent(record.normalProb)}`,
    `Abnormal 概率：${percent(record.abnormalProb)}`,
    `推理耗时：${seconds(record.inferenceTime)}`,
    `图像数量：${record.imageCount ?? 0} 张`,
    `诊断时间：${formatDate(record.createdAt)}`
  ].join('\n')
  const url = URL.createObjectURL(new Blob([`\uFEFF${text}`], { type: 'text/plain;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = `筛查记录_${record.medicalNo || record.id}.txt`
  link.click()
  URL.revokeObjectURL(url)
  ElMessage.success('TXT 已导出')
}
</script>

<style scoped>
.records-view { width: 100%; max-width: none; margin: 0; display: grid; gap: 18px; }.records-heading { display: flex; align-items: center; justify-content: space-between; gap: 16px; }.records-heading p { margin: 0; color: #2d8cf0; font-size: 13px; font-weight: 800; }.records-heading h2 { margin: 4px 0 0; color: #17233d; font-size: 26px; font-weight: 800; }.records-actions, .filter-bar, .pagination-row { display: flex; align-items: center; gap: 10px; }.records-panel { min-width: 0; border: 1px solid #e0eaf2; border-radius: 8px; background: #fff; box-shadow: 0 2px 8px rgba(23, 35, 61, .04); }.filter-bar { flex-wrap: wrap; padding: 14px; border-bottom: 1px solid #e6edf3; }.filter-bar :deep(.el-input) { width: 238px; }.filter-bar :deep(.el-select) { width: 138px; }.table-meta { display: flex; justify-content: space-between; gap: 12px; padding: 12px 14px 0; color: #718096; font-size: 12px; }.records-table { margin-top: 8px; }.records-table :deep(.el-table__row) { cursor: pointer; }.record-row-actions { display: inline-flex; align-items: center; justify-content: center; gap: 8px; white-space: nowrap; }.record-row-actions :deep(.el-button) { margin-left: 0; padding: 0 4px; }.pagination-row { justify-content: space-between; padding: 14px; color: #718096; font-size: 12px; }.records-table strong { color: #24364b; }.records-panel :deep(.el-empty) { padding: 44px 0; }
:global(.dark) .records-heading h2, :global(.dark) .records-table strong { color: #f4f8fc; }:global(.dark) .records-panel { border-color: #2a4056; background: #142131; }:global(.dark) .filter-bar { border-color: #27394f; }
@media (max-width: 720px) { .records-heading { align-items: flex-start; flex-direction: column; }.filter-bar { align-items: stretch; }.filter-bar :deep(.el-input), .filter-bar :deep(.el-select), .filter-bar :deep(.el-date-editor) { width: 100%; }.pagination-row { align-items: flex-start; flex-direction: column; } }
</style>
