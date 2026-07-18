<template>
  <div class="admin-dashboard-view">
    <section class="admin-heading"><div><p>系统管理</p><h2>管理数据总览</h2></div><el-tag :type="stats.modelAvailable ? 'success' : 'danger'" effect="light">模型{{ stats.modelAvailable ? '可用' : '不可用' }}</el-tag></section>
    <section class="metric-grid">
      <article><span>筛查总数</span><strong>{{ stats.totalScreenings }}</strong><small>已保存筛查记录</small></article>
      <article><span>启用用户</span><strong>{{ stats.enabledUsers }} / {{ stats.totalUsers }}</strong><small>当前可登录账号</small></article>
      <article><span>异常率</span><strong>{{ stats.abnormalRate.toFixed(1) }}%</strong><small>全部筛查结果</small></article>
      <article><span>待随访患者</span><strong>{{ stats.pendingPatients }}</strong><small>需要进一步处理</small></article>
    </section>
    <section class="dashboard-grid">
      <article class="admin-panel"><header><h3>近期活动</h3><span>最近 5 条</span></header><el-empty v-if="!stats.recentActivity.length" :image-size="64" description="暂无审计活动" /><div v-else class="activity-list"><button v-for="log in stats.recentActivity" :key="log.id" type="button" @click="selectedLog = log"><span><strong>{{ log.action || '-' }}</strong><small>{{ log.username || '-' }} · {{ log.module || '-' }}</small></span><time>{{ formatDate(log.timestamp) }}</time></button></div></article>
      <article class="admin-panel"><header><h3>角色分布</h3><span>全部账号</span></header><div class="role-list"><div><span>管理员</span><strong>{{ stats.roleDistribution.admin }}</strong></div><div><span>医生</span><strong>{{ stats.roleDistribution.doctor }}</strong></div></div></article>
    </section>
    <LogDetailDrawer v-model="drawerVisible" :log="selectedLog" />
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import LogDetailDrawer from '../components/LogDetailDrawer.vue'
import { deriveAdminStatistics } from '../domain/admin'
const props = defineProps({ records: { type: Array, default: () => [] }, users: { type: Array, default: () => [] }, patients: { type: Array, default: () => [] }, logs: { type: Array, default: () => [] }, modelSettings: { type: Object, default: null }, modelHealth: { type: Object, default: null } })
const selectedLog = ref(null)
const drawerVisible = ref(false)
const stats = computed(() => deriveAdminStatistics(props.records, props.users, props.patients, props.logs, props.modelSettings, props.modelHealth))
watch(selectedLog, (log) => { drawerVisible.value = Boolean(log) })
function formatDate(value) { const date = new Date(value); return Number.isNaN(date.getTime()) ? '-' : date.toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false }) }
</script>

<style scoped>
.admin-dashboard-view { width: 100%; max-width: none; margin: 0; display: grid; gap: 18px; }.admin-heading, .admin-panel header { display: flex; align-items: center; justify-content: space-between; gap: 14px; }.admin-heading p { margin: 0; color: #2d8cf0; font-size: 13px; font-weight: 800; }.admin-heading h2 { margin: 4px 0 0; color: #17233d; font-size: 26px; font-weight: 800; }.metric-grid { display: grid; grid-template-columns: repeat(4, minmax(220px, 1fr)); gap: 12px; }.metric-grid article, .admin-panel { border: 1px solid #e0eaf2; border-radius: 8px; background: #fff; box-shadow: 0 2px 8px rgba(23, 35, 61, .04); }.metric-grid article { display: grid; gap: 6px; padding: 16px; }.metric-grid span, .metric-grid small, .admin-panel header span { color: #718096; font-size: 12px; }.metric-grid strong { color: #24364b; font-size: 24px; }.dashboard-grid { display: grid; grid-template-columns: minmax(520px, 1.5fr) minmax(320px, .8fr); gap: 12px; }.admin-panel header { padding: 14px; border-bottom: 1px solid #e6edf3; }.admin-panel h3 { margin: 0; color: #24364b; font-size: 15px; }.activity-list { display: grid; }.activity-list button { display: flex; align-items: center; justify-content: space-between; gap: 12px; border: 0; border-bottom: 1px solid #edf2f6; background: transparent; padding: 12px 14px; text-align: left; cursor: pointer; }.activity-list button:last-child { border-bottom: 0; }.activity-list button:hover { background: #f6faff; }.activity-list span { display: grid; gap: 3px; }.activity-list strong { color: #24364b; font-size: 13px; }.activity-list small, .activity-list time { color: #718096; font-size: 12px; }.role-list { display: grid; gap: 10px; padding: 14px; }.role-list div { display: flex; align-items: center; justify-content: space-between; border: 1px solid #e6edf3; border-radius: 6px; background: #f9fbfd; padding: 12px; color: #718096; font-size: 13px; }.role-list strong { color: #24364b; font-size: 20px; }:global(.dark) .admin-heading h2, :global(.dark) .metric-grid strong, :global(.dark) .admin-panel h3, :global(.dark) .activity-list strong, :global(.dark) .role-list strong { color: #f4f8fc; }:global(.dark) .metric-grid article, :global(.dark) .admin-panel { border-color: #2a4056; background: #142131; }:global(.dark) .admin-panel header, :global(.dark) .activity-list button { border-color: #27394f; }:global(.dark) .activity-list button:hover, :global(.dark) .role-list div { border-color: #2d4258; background: #17293a; }
@media (max-width: 1180px) { .metric-grid { grid-template-columns: repeat(2, minmax(220px, 1fr)); }.dashboard-grid { grid-template-columns: 1fr; } } @media (max-width: 520px) { .metric-grid { grid-template-columns: 1fr; }.activity-list button { align-items: flex-start; flex-direction: column; } }
</style>
