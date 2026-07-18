<template>
  <div class="workbench-view">
    <section class="workbench-heading">
      <div>
        <p>筛查工作台</p>
        <h2>今日筛查概览</h2>
      </div>
      <div class="quick-actions" aria-label="快捷操作">
        <el-button type="primary" :icon="DataAnalysis" @click="emit('open-screening')">开始筛查</el-button>
        <el-button :icon="Document" @click="emit('open-records')">筛查记录</el-button>
        <el-button :icon="Files" @click="emit('open-patients')">患者档案</el-button>
      </div>
    </section>

    <section class="metric-grid" aria-label="筛查统计">
      <article class="metric-card blue"><span>今日筛查</span><strong>{{ stats.todayCount }}</strong><small>例</small></article>
      <article class="metric-card coral"><span>异常占比</span><strong>{{ percentage(stats.abnormalRate) }}</strong><small>全部记录</small></article>
      <article class="metric-card teal"><span>平均推理耗时</span><strong>{{ seconds(stats.averageInferenceTime) }}</strong><small>每次诊断</small></article>
      <article class="metric-card amber"><span>待处理异常</span><strong>{{ stats.pendingAbnormalReviews }}</strong><small>例</small></article>
    </section>

    <section class="workbench-grid">
      <article class="panel recent-panel">
        <header class="panel-heading">
          <div><h3>最近筛查记录</h3><p>按诊断时间排序，展示最近五条</p></div>
          <el-button text type="primary" @click="emit('open-records')">查看全部</el-button>
        </header>
        <el-table v-if="stats.recentRecords.length" :data="stats.recentRecords" size="small" @row-click="emit('open-records')">
          <el-table-column prop="patientName" label="患者" min-width="108" />
          <el-table-column prop="medicalNo" label="病历号" min-width="128" />
          <el-table-column label="结果" width="110">
            <template #default="{ row }"><el-tag size="small" :type="tagType(row)">{{ label(row) }}</el-tag></template>
          </el-table-column>
          <el-table-column label="时间" min-width="150"><template #default="{ row }">{{ formatDate(row.createdAt) }}</template></el-table-column>
        </el-table>
        <el-empty v-else :image-size="68" description="暂无筛查记录">
          <el-button type="primary" @click="emit('open-screening')">开始首例筛查</el-button>
        </el-empty>
      </article>

      <article class="panel followup-panel">
        <header class="panel-heading"><div><h3>随访提醒</h3><p>异常筛查患者待跟进</p></div><el-tag type="warning" effect="light">{{ stats.followUpReminders.length }} 待办</el-tag></header>
        <div v-if="stats.followUpReminders.length" class="followup-list">
          <button v-for="patient in stats.followUpReminders" :key="patient.id" type="button" @click="emit('open-patients')">
            <span class="patient-avatar">{{ patient.name?.slice(0, 1) || '-' }}</span>
            <span><strong>{{ patient.name }}</strong><small>{{ patient.medicalNo }}</small></span>
            <el-tag size="small" type="danger">待随访</el-tag>
          </button>
        </div>
        <el-empty v-else :image-size="68" description="暂无待随访患者">
          <el-button text type="primary" @click="emit('open-patients')">查看患者档案</el-button>
        </el-empty>
      </article>
    </section>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { DataAnalysis, Document, Files } from '@element-plus/icons-vue'
import { deriveWorkbenchStats } from '../domain/statistics'

const props = defineProps({
  records: { type: Array, default: () => [] },
  patients: { type: Array, default: () => [] }
})
const emit = defineEmits(['open-screening', 'open-records', 'open-patients'])
const stats = computed(() => deriveWorkbenchStats(props.records, props.patients))

function label(record) {
  return Number(record.prediction) === 1 || record.predictionLabel === 'Abnormal' ? 'Abnormal' : 'Normal'
}

function tagType(record) {
  return label(record) === 'Abnormal' ? 'danger' : 'primary'
}

function percentage(value) {
  return `${Number(value || 0).toFixed(1)}%`
}

function seconds(value) {
  return `${Number(value || 0).toFixed(3)} s`
}

function formatDate(value) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '-' : date.toLocaleString('zh-CN', { hour12: false })
}
</script>

<style scoped>
.workbench-view { width: 100%; max-width: none; margin: 0; display: grid; gap: 18px; }
.workbench-heading, .panel-heading { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
.workbench-heading p { margin: 0; color: #2d8cf0; font-size: 13px; font-weight: 800; }
.workbench-heading h2 { margin: 4px 0 0; color: #17233d; font-size: 26px; font-weight: 800; }
.quick-actions { display: flex; flex-wrap: wrap; gap: 10px; justify-content: flex-end; }
.metric-grid { display: grid; grid-template-columns: repeat(4, minmax(220px, 1fr)); gap: 14px; }
.metric-card { position: relative; overflow: hidden; min-height: 126px; border: 1px solid #e0eaf2; border-radius: 8px; background: #fff; padding: 18px; box-shadow: 0 2px 8px rgba(23, 35, 61, 0.04); }
.metric-card::before { position: absolute; top: 0; left: 0; width: 5px; height: 100%; background: #2d8cf0; content: ''; }
.metric-card.coral::before { background: #f9735b; }.metric-card.teal::before { background: #18a999; }.metric-card.amber::before { background: #d98b24; }
.metric-card span, .metric-card small { display: block; color: #718096; font-size: 12px; }.metric-card strong { display: inline-block; margin: 13px 7px 0 0; color: #17233d; font-size: 30px; line-height: 1; }.metric-card small { display: inline; }
.workbench-grid { display: grid; grid-template-columns: minmax(520px, 1.65fr) minmax(320px, .85fr); gap: 18px; }
.panel { min-width: 0; border: 1px solid #e0eaf2; border-radius: 8px; background: #fff; box-shadow: 0 2px 8px rgba(23, 35, 61, 0.04); }
.panel-heading { min-height: 68px; padding: 14px 18px; border-bottom: 1px solid #e6edf3; }.panel-heading h3 { margin: 0; color: #17233d; font-size: 16px; font-weight: 800; }.panel-heading p { margin: 4px 0 0; color: #718096; font-size: 12px; }
.recent-panel :deep(.el-table) { cursor: pointer; }.followup-list { display: grid; padding: 8px 14px; }.followup-list button { width: 100%; display: grid; grid-template-columns: 34px minmax(0, 1fr) auto; align-items: center; gap: 10px; border: 0; border-bottom: 1px solid #edf2f6; background: transparent; padding: 11px 4px; color: #24364b; text-align: left; cursor: pointer; }.followup-list button:last-child { border-bottom: 0; }.followup-list button:hover { background: #f7fbff; }.patient-avatar { width: 32px; height: 32px; display: grid; place-items: center; border-radius: 6px; background: #eaf5ff; color: #2d8cf0; font-size: 13px; font-weight: 800; }.followup-list strong, .followup-list small { display: block; }.followup-list strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }.followup-list small { margin-top: 3px; color: #718096; font-size: 12px; }
:global(.dark) .workbench-heading h2, :global(.dark) .metric-card strong, :global(.dark) .panel-heading h3, :global(.dark) .followup-list strong { color: #f4f8fc; }:global(.dark) .metric-card, :global(.dark) .panel { border-color: #2a4056; background: #142131; }:global(.dark) .panel-heading, :global(.dark) .followup-list button { border-color: #27394f; }:global(.dark) .followup-list button:hover { background: #1a2b3e; }:global(.dark) .patient-avatar { background: #1d3853; }
@media (max-width: 1180px) { .metric-grid { grid-template-columns: repeat(2, minmax(220px, 1fr)); }.workbench-grid { grid-template-columns: 1fr; } }
@media (max-width: 640px) { .workbench-heading { align-items: flex-start; flex-direction: column; }.quick-actions { justify-content: flex-start; }.metric-grid { grid-template-columns: 1fr; } }
</style>
