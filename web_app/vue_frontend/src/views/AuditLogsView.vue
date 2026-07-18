<template>
  <div class="audit-logs-view">
    <section class="admin-heading"><div><p>系统管理</p><h2>系统审计日志</h2></div></section>
    <section class="admin-panel">
      <div class="filter-bar"><el-input v-model="filters.keyword" clearable :prefix-icon="Search" placeholder="用户、动作或详情" /><el-select v-model="filters.module"><el-option label="全部模块" value="all" /><el-option v-for="module in modules" :key="module" :label="module" :value="module" /></el-select><el-select v-model="filters.status"><el-option label="全部状态" value="all" /><el-option label="成功" value="success" /><el-option label="失败" value="failed" /></el-select><el-date-picker v-model="filters.dates" type="daterange" value-format="YYYY-MM-DD" range-separator="至" start-placeholder="开始日期" end-placeholder="结束日期" /><el-button :icon="RefreshLeft" @click="resetFilters">重置</el-button></div>
      <template v-if="logs.length"><div class="table-meta"><span>共 {{ filteredLogs.length }} 条日志</span><span v-if="!filteredLogs.length">没有匹配当前筛选条件的日志</span></div><el-table v-if="filteredLogs.length" :data="pageLogs" size="small" class="logs-table" @row-click="openLog"><el-table-column label="时间" min-width="164"><template #default="{ row }">{{ formatDate(row.timestamp) }}</template></el-table-column><el-table-column prop="username" label="用户" min-width="108" /><el-table-column prop="module" label="模块" min-width="128" /><el-table-column prop="action" label="动作" min-width="148" /><el-table-column label="状态" width="90"><template #default="{ row }"><el-tag size="small" :type="row.status === 'success' ? 'success' : 'danger'">{{ row.status === 'success' ? '成功' : '失败' }}</el-tag></template></el-table-column><el-table-column label="操作" width="82" fixed="right"><template #default="{ row }"><el-button text type="primary" @click.stop="openLog(row)">详情</el-button></template></el-table-column></el-table><el-empty v-else :image-size="72" description="没有匹配当前筛选条件的日志" /><div v-if="filteredLogs.length" class="pagination-row"><span>第 {{ currentPage }} / {{ totalPages }} 页</span><el-pagination v-model:current-page="currentPage" :page-size="pageSize" :total="filteredLogs.length" layout="prev, pager, next" background /></div></template>
      <el-empty v-else :image-size="88" description="暂无审计日志" />
    </section>
    <LogDetailDrawer v-model="drawerVisible" :log="selectedLog" />
  </div>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { RefreshLeft, Search } from '@element-plus/icons-vue'
import LogDetailDrawer from '../components/LogDetailDrawer.vue'
import { filterAuditLogs } from '../domain/admin'
const props = defineProps({ logs: { type: Array, default: () => [] } })
const pageSize = 10
const currentPage = ref(1)
const drawerVisible = ref(false)
const selectedLog = ref(null)
const filters = reactive({ keyword: '', module: 'all', status: 'all', dates: [] })
const modules = computed(() => [...new Set(props.logs.map((log) => log.module).filter(Boolean))].sort())
const filteredLogs = computed(() => filterAuditLogs(props.logs, filters))
const totalPages = computed(() => Math.max(1, Math.ceil(filteredLogs.value.length / pageSize)))
const pageLogs = computed(() => filteredLogs.value.slice((currentPage.value - 1) * pageSize, currentPage.value * pageSize))
watch(() => [filters.keyword, filters.module, filters.status, ...(filters.dates ?? [])], () => { currentPage.value = 1 })
watch([totalPages, () => props.logs.length], () => { if (currentPage.value > totalPages.value) currentPage.value = totalPages.value }, { immediate: true })
function resetFilters() { filters.keyword = ''; filters.module = 'all'; filters.status = 'all'; filters.dates = [] }
function openLog(log) { selectedLog.value = log; drawerVisible.value = true }
function formatDate(value) { const date = new Date(value); return Number.isNaN(date.getTime()) ? '-' : date.toLocaleString('zh-CN', { hour12: false }) }
</script>

<style scoped>
.audit-logs-view { width: 100%; max-width: none; margin: 0; display: grid; gap: 18px; }.admin-heading, .filter-bar, .pagination-row, .table-meta { display: flex; align-items: center; gap: 10px; }.admin-heading p { margin: 0; color: #2d8cf0; font-size: 13px; font-weight: 800; }.admin-heading h2 { margin: 4px 0 0; color: #17233d; font-size: 26px; font-weight: 800; }.admin-panel { min-width: 0; border: 1px solid #e0eaf2; border-radius: 8px; background: #fff; box-shadow: 0 2px 8px rgba(23, 35, 61, .04); }.filter-bar { flex-wrap: wrap; padding: 14px; border-bottom: 1px solid #e6edf3; }.filter-bar :deep(.el-input) { width: 228px; }.filter-bar :deep(.el-select) { width: 132px; }.filter-bar :deep(.el-date-editor) { width: 260px; }.table-meta { justify-content: space-between; padding: 12px 14px 0; color: #718096; font-size: 12px; }.logs-table :deep(.el-table__row) { cursor: pointer; }.pagination-row { justify-content: space-between; padding: 14px; color: #718096; font-size: 12px; }.admin-panel :deep(.el-empty) { padding: 42px 0; }:global(.dark) .admin-heading h2 { color: #f4f8fc; }:global(.dark) .admin-panel { border-color: #2a4056; background: #142131; }:global(.dark) .filter-bar { border-color: #27394f; }
@media (max-width: 720px) { .filter-bar { align-items: stretch; }.filter-bar :deep(.el-input), .filter-bar :deep(.el-select), .filter-bar :deep(.el-date-editor) { width: 100%; }.pagination-row { align-items: flex-start; flex-direction: column; } }
</style>
