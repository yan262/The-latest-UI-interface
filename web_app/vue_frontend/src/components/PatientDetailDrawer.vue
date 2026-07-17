<template>
  <el-drawer
    :model-value="modelValue"
    class="patient-detail-drawer"
    direction="rtl"
    size="min(620px, 100vw)"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <template #header>
      <div class="drawer-heading">
        <span>患者档案详情</span>
        <small>{{ patient?.medicalNo || '-' }}</small>
      </div>
    </template>

    <template v-if="patient">
      <section class="detail-section">
        <div class="patient-summary">
          <span>{{ patient.name?.slice(0, 1) || '-' }}</span>
          <div><strong>{{ patient.name || '-' }}</strong><small>{{ patient.medicalNo || '-' }}</small></div>
          <el-tag size="small" :type="statusType(patient.followUpStatus)">{{ statusLabel(patient.followUpStatus) }}</el-tag>
        </div>
      </section>

      <section class="detail-section">
        <h3>基本信息</h3>
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="年龄">{{ patient.age ?? '-' }}</el-descriptions-item>
          <el-descriptions-item label="联系电话">{{ patient.phone || '-' }}</el-descriptions-item>
          <el-descriptions-item label="HPV/TCT 初筛备注" :span="2">{{ patient.hpvTct || '-' }}</el-descriptions-item>
          <el-descriptions-item label="创建时间">{{ formatDate(patient.createdAt) }}</el-descriptions-item>
          <el-descriptions-item label="更新时间">{{ formatDate(patient.updatedAt) }}</el-descriptions-item>
        </el-descriptions>
      </section>

      <section class="detail-section">
        <div class="section-heading"><h3>关联筛查记录</h3><el-tag size="small" effect="plain">{{ linkedRecords.length }} 条</el-tag></div>
        <el-table v-if="linkedRecords.length" :data="linkedRecords" size="small" class="linked-records-table">
          <el-table-column label="筛查时间" min-width="144"><template #default="{ row }">{{ formatDate(row.createdAt) }}</template></el-table-column>
          <el-table-column label="结果" width="96"><template #default="{ row }"><el-tag size="small" :type="recordType(row)">{{ recordStatus(row) }}</el-tag></template></el-table-column>
          <el-table-column label="Normal" width="88"><template #default="{ row }">{{ percent(row.normalProb) }}</template></el-table-column>
          <el-table-column label="Abnormal" width="94"><template #default="{ row }">{{ percent(row.abnormalProb) }}</template></el-table-column>
        </el-table>
        <el-empty v-else :image-size="56" description="暂无关联筛查记录" />
      </section>
    </template>
  </el-drawer>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  modelValue: Boolean,
  patient: { type: Object, default: null },
  records: { type: Array, default: () => [] }
})
const emit = defineEmits(['update:modelValue'])

const linkedRecords = computed(() => props.records
  .filter((record) => record.patientId === props.patient?.id)
  .sort((first, second) => new Date(second.createdAt || 0).getTime() - new Date(first.createdAt || 0).getTime()))

function statusLabel(status) {
  return ({ pending: '待随访', scheduled: '已预约', completed: '已完成' })[status] ?? '未设置'
}

function statusType(status) {
  return ({ pending: 'warning', scheduled: 'primary', completed: 'success' })[status] ?? 'info'
}

function recordStatus(record) {
  return record.predictionLabel || (Number(record.prediction) === 1 ? 'Abnormal' : 'Normal')
}

function recordType(record) {
  return recordStatus(record) === 'Abnormal' ? 'danger' : 'primary'
}

function percent(value) {
  return `${(Number(value || 0) * 100).toFixed(2)}%`
}

function formatDate(value) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '-' : date.toLocaleString('zh-CN', { hour12: false })
}
</script>

<style scoped>
.drawer-heading { display: grid; gap: 4px; color: #17233d; font-size: 18px; font-weight: 800; }.drawer-heading small { color: #718096; font-size: 12px; font-weight: 500; }
.detail-section + .detail-section { margin-top: 24px; }.detail-section h3 { margin: 0; color: #17233d; font-size: 14px; font-weight: 800; }.section-heading { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
.patient-summary { display: grid; grid-template-columns: 44px minmax(0, 1fr) auto; align-items: center; gap: 12px; border-left: 5px solid #2d8cf0; border-radius: 8px; background: #f2f8ff; padding: 14px; }.patient-summary > span { width: 42px; height: 42px; display: grid; place-items: center; border-radius: 6px; background: #d9efff; color: #1976c8; font-size: 18px; font-weight: 800; }.patient-summary strong, .patient-summary small { display: block; }.patient-summary strong { color: #17233d; }.patient-summary small { margin-top: 3px; color: #718096; font-size: 12px; }.linked-records-table { width: 100%; }
:global(.dark) .drawer-heading, :global(.dark) .detail-section h3, :global(.dark) .patient-summary strong { color: #f4f8fc; }:global(.dark) .patient-summary { background: #17293a; }:global(.dark) .patient-summary > span { background: #1d3853; }
@media (max-width: 460px) { .patient-summary { grid-template-columns: 42px minmax(0, 1fr); }.patient-summary :deep(.el-tag) { grid-column: 2; justify-self: start; } }
</style>
