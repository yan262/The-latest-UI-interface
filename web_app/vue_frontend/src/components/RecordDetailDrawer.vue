<template>
  <el-drawer
    :model-value="modelValue"
    class="record-detail-drawer"
    direction="rtl"
    size="min(520px, 100vw)"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <template #header>
      <div class="drawer-heading">
        <span>筛查记录详情</span>
        <small>{{ formatDate(record?.createdAt) }}</small>
      </div>
    </template>

    <template v-if="record">
      <section class="detail-result" :class="isAbnormal ? 'abnormal' : 'normal'">
        <span>AI 诊断结论</span>
        <strong>{{ isAbnormal ? '宫颈异常' : '宫颈正常' }}</strong>
        <el-tag :type="isAbnormal ? 'danger' : 'primary'" effect="light">
          {{ isAbnormal ? 'Abnormal' : 'Normal' }}
        </el-tag>
      </section>

      <section class="detail-section">
        <h3>患者快照</h3>
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="姓名">{{ patient.name || '-' }}</el-descriptions-item>
          <el-descriptions-item label="病历号">{{ patient.medicalNo || '-' }}</el-descriptions-item>
          <el-descriptions-item label="年龄">{{ patient.age ?? '-' }}</el-descriptions-item>
          <el-descriptions-item label="检查日期">{{ patient.examDate || '-' }}</el-descriptions-item>
          <el-descriptions-item label="HPV/TCT" :span="2">{{ patient.hpvTct || '-' }}</el-descriptions-item>
        </el-descriptions>
      </section>

      <section class="detail-section">
        <h3>推理参数</h3>
        <div class="probability-grid">
          <div><span>Normal 概率</span><strong>{{ percent(record.normalProb) }}</strong></div>
          <div><span>Abnormal 概率</span><strong>{{ percent(record.abnormalProb) }}</strong></div>
          <div><span>推理耗时</span><strong>{{ seconds(record.inferenceTime) }}</strong></div>
          <div><span>图像数量</span><strong>{{ record.imageCount ?? 0 }} 张</strong></div>
        </div>
      </section>

      <section class="detail-section">
        <h3>图像缩略图</h3>
        <div v-if="safeThumbnails.length" class="thumbnail-grid">
          <el-image
            v-for="(thumbnail, index) in safeThumbnails"
            :key="`${record.id}-${index}`"
            :src="thumbnail"
            :preview-src-list="safeThumbnails"
            :initial-index="index"
            preview-teleported
            fit="cover"
          />
        </div>
        <el-empty v-else :image-size="56" description="无可安全预览的图像" />
      </section>
    </template>

    <template #footer>
      <div class="drawer-actions">
        <el-button :icon="Download" @click="emit('export', record)">导出 TXT</el-button>
        <el-button type="danger" plain :icon="Delete" @click="emit('delete', record)">删除记录</el-button>
      </div>
    </template>
  </el-drawer>
</template>

<script setup>
import { computed } from 'vue'
import { Delete, Download } from '@element-plus/icons-vue'
import { filterSafeHistoryImages } from '../domain/media'

const props = defineProps({
  modelValue: Boolean,
  record: {
    type: Object,
    default: null
  }
})

const emit = defineEmits(['update:modelValue', 'export', 'delete'])

const safeThumbnails = computed(() => filterSafeHistoryImages(props.record?.thumbnails))
const patient = computed(() => ({
  ...(props.record?.patientSnapshot ?? {}),
  name: props.record?.patientName ?? props.record?.patientSnapshot?.name ?? '',
  medicalNo: props.record?.medicalNo ?? props.record?.patientSnapshot?.medicalNo ?? ''
}))
const isAbnormal = computed(() => Number(props.record?.prediction) === 1 || props.record?.predictionLabel === 'Abnormal')

function percent(value) {
  return `${(Number(value || 0) * 100).toFixed(2)}%`
}

function seconds(value) {
  return `${Number(value || 0).toFixed(3)} s`
}

function formatDate(value) {
  if (!value) return '-'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '-' : date.toLocaleString('zh-CN', { hour12: false })
}
</script>

<style scoped>
.drawer-heading {
  display: grid;
  gap: 4px;
  color: #17233d;
  font-size: 18px;
  font-weight: 800;
}

.drawer-heading small {
  color: #718096;
  font-size: 12px;
  font-weight: 500;
}

.detail-result {
  display: grid;
  gap: 6px;
  margin-bottom: 22px;
  border-left: 5px solid #2d8cf0;
  border-radius: 8px;
  background: #f2f8ff;
  padding: 16px;
}

.detail-result.abnormal {
  border-left-color: #f9735b;
  background: #fff4f0;
}

.detail-result span,
.probability-grid span {
  color: #718096;
  font-size: 12px;
}

.detail-result strong {
  color: #17233d;
  font-size: 24px;
}

.detail-section + .detail-section {
  margin-top: 24px;
}

.detail-section h3 {
  margin: 0 0 10px;
  color: #17233d;
  font-size: 14px;
  font-weight: 800;
}

.probability-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.probability-grid div {
  border: 1px solid #e0eaf2;
  border-radius: 8px;
  background: #f9fbfd;
  padding: 12px;
}

.probability-grid span,
.probability-grid strong {
  display: block;
}

.probability-grid strong {
  margin-top: 5px;
  color: #24364b;
  font-size: 16px;
}

.thumbnail-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.thumbnail-grid :deep(.el-image) {
  aspect-ratio: 1;
  border: 1px solid #dbe6ef;
  border-radius: 6px;
  cursor: zoom-in;
}

.drawer-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

:global(.dark) .drawer-heading,
:global(.dark) .detail-result strong,
:global(.dark) .detail-section h3,
:global(.dark) .probability-grid strong {
  color: #f4f8fc;
}

:global(.dark) .detail-result,
:global(.dark) .probability-grid div {
  border-color: #2d4258;
  background: #17293a;
}

:global(.dark) .detail-result.abnormal {
  background: #38231f;
}
</style>
