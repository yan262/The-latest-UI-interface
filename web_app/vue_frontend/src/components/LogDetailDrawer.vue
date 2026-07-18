<template>
  <el-drawer :model-value="modelValue" direction="rtl" size="min(500px, 100vw)" @update:model-value="emit('update:modelValue', $event)">
    <template #header><div class="drawer-heading"><span>审计日志详情</span><small>{{ formatDate(log?.timestamp) }}</small></div></template>
    <el-empty v-if="!log" :image-size="72" description="未选择日志" />
    <template v-else>
      <section class="status-banner" :class="log.status === 'success' ? 'success' : 'failed'"><span>执行状态</span><strong>{{ log.status === 'success' ? '成功' : '失败' }}</strong></section>
      <el-descriptions :column="1" border size="small">
        <el-descriptions-item label="时间">{{ formatDate(log.timestamp) }}</el-descriptions-item>
        <el-descriptions-item label="操作用户">{{ log.username || '-' }}</el-descriptions-item>
        <el-descriptions-item label="角色">{{ roleLabel(log.role) }}</el-descriptions-item>
        <el-descriptions-item label="模块">{{ log.module || '-' }}</el-descriptions-item>
        <el-descriptions-item label="动作">{{ log.action || '-' }}</el-descriptions-item>
        <el-descriptions-item label="详情">{{ log.detail || '-' }}</el-descriptions-item>
        <el-descriptions-item label="日志编号">{{ log.id || '-' }}</el-descriptions-item>
      </el-descriptions>
    </template>
  </el-drawer>
</template>

<script setup>
defineProps({ modelValue: Boolean, log: { type: Object, default: null } })
const emit = defineEmits(['update:modelValue'])
function formatDate(value) { const date = new Date(value); return Number.isNaN(date.getTime()) ? '-' : date.toLocaleString('zh-CN', { hour12: false }) }
function roleLabel(role) { return role === 'admin' ? '管理员' : role === 'doctor' ? '医生' : '-' }
</script>

<style scoped>
.drawer-heading { display: grid; gap: 4px; color: #17233d; font-size: 18px; font-weight: 800; }.drawer-heading small { color: #718096; font-size: 12px; font-weight: 500; }.status-banner { display: grid; gap: 4px; margin-bottom: 20px; border-left: 5px solid #2d8cf0; border-radius: 8px; background: #f2f8ff; padding: 14px; }.status-banner.failed { border-left-color: #f56c6c; background: #fff3f3; }.status-banner span { color: #718096; font-size: 12px; }.status-banner strong { color: #17233d; font-size: 20px; }:global(.dark) .drawer-heading, :global(.dark) .status-banner strong { color: #f4f8fc; }:global(.dark) .status-banner { background: #17293a; }:global(.dark) .status-banner.failed { background: #38231f; }
</style>
