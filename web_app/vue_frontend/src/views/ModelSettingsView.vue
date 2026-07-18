<template>
  <div class="model-settings-view">
    <section class="admin-heading"><div><p>系统管理</p><h2>AI 模型配置</h2></div><el-tag :type="modelHealth ? 'success' : 'danger'" effect="light">服务{{ modelHealth ? '在线' : '不可用' }}</el-tag></section>
    <section class="settings-layout"><article class="admin-panel"><header><h3>推理参数</h3><span>保存后立即生效</span></header><el-form label-position="top" :model="form" @submit.prevent="save"><el-form-item label="模型名称" :error="errorFor('modelName')"><el-input v-model="form.modelName" maxlength="80" /></el-form-item><el-form-item label="模型版本" :error="errorFor('version')"><el-input v-model="form.version" maxlength="40" /></el-form-item><div class="number-grid"><el-form-item label="异常阈值" :error="errorFor('abnormalThreshold')"><el-input-number v-model="form.abnormalThreshold" :min="0.1" :max="0.9" :step="0.05" :precision="2" /></el-form-item><el-form-item label="最少图像数"><el-input-number v-model="form.minimumImages" :min="3" :max="4" :step="1" controls-position="right" /></el-form-item><el-form-item label="最多图像数"><el-input-number v-model="form.maximumImages" :min="3" :max="4" :step="1" controls-position="right" /></el-form-item></div></el-form><footer><el-button @click="confirmReset">恢复已保存配置</el-button><el-button type="primary" @click="save">保存配置</el-button></footer></article>
      <aside class="admin-panel status-panel"><header><h3>服务状态</h3><el-tag size="small" :type="modelHealth ? 'success' : 'danger'">{{ modelHealth ? '在线' : '不可用' }}</el-tag></header><dl><div><dt>最近更新</dt><dd>{{ formatDate(modelSettings?.updatedAt) }}</dd></div><div><dt>更新用户</dt><dd>{{ modelSettings?.updatedBy || '-' }}</dd></div><div><dt>接口状态</dt><dd>{{ modelHealth?.message || (modelHealth ? '模型服务响应正常' : '未检测到可用模型服务') }}</dd></div></dl></aside></section>
  </div>
</template>

<script setup>
import { reactive, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { validateModelSettings } from '../domain/admin'
const props = defineProps({ modelSettings: { type: Object, default: null }, modelHealth: { type: Object, default: null }, saveModelSettings: { type: Function, required: true } })
const form = reactive(defaultForm())
const errors = reactive({})
watch(() => props.modelSettings, () => resetForm(), { deep: true, immediate: true })
function defaultForm() { return { modelName: '', version: '', abnormalThreshold: 0.5, minimumImages: 3, maximumImages: 4 } }
function resetForm() { Object.assign(form, defaultForm(), props.modelSettings ? { ...props.modelSettings } : {}); Object.keys(errors).forEach((key) => delete errors[key]) }
function errorFor(field) { return errors[field] ?? '' }
function save() { const result = validateModelSettings(form); Object.keys(errors).forEach((key) => delete errors[key]); if (!result.valid) { errors[result.field] = result.message; return }; try { props.saveModelSettings(result.value); ElMessage.success('模型配置已保存') } catch (error) { ElMessage.error(error.message || '保存模型配置失败') } }
async function confirmReset() { try { await ElMessageBox.confirm('确定放弃未保存的模型配置修改吗？', '恢复配置', { type: 'warning', confirmButtonText: '恢复配置', cancelButtonText: '取消' }); resetForm(); ElMessage.success('已恢复已保存配置') } catch (error) { if (error !== 'cancel' && error !== 'close') ElMessage.error('恢复配置失败') } }
function formatDate(value) { const date = new Date(value); return Number.isNaN(date.getTime()) ? '-' : date.toLocaleString('zh-CN', { hour12: false }) }
</script>

<style scoped>
.model-settings-view { width: 100%; max-width: none; margin: 0; display: grid; gap: 18px; }.admin-heading, .admin-panel header, .admin-panel footer { display: flex; align-items: center; justify-content: space-between; gap: 12px; }.admin-heading p { margin: 0; color: #2d8cf0; font-size: 13px; font-weight: 800; }.admin-heading h2 { margin: 4px 0 0; color: #17233d; font-size: 26px; font-weight: 800; }.settings-layout { display: grid; grid-template-columns: minmax(560px, 1.6fr) minmax(320px, .8fr); gap: 14px; align-items: start; }.admin-panel { border: 1px solid #e0eaf2; border-radius: 8px; background: #fff; box-shadow: 0 2px 8px rgba(23, 35, 61, .04); }.admin-panel header { padding: 14px; border-bottom: 1px solid #e6edf3; }.admin-panel header h3 { margin: 0; color: #24364b; font-size: 15px; }.admin-panel header span { color: #718096; font-size: 12px; }.admin-panel :deep(.el-form) { padding: 14px 14px 0; }.admin-panel :deep(.el-input-number) { width: 100%; }.number-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }.admin-panel footer { justify-content: flex-end; padding: 14px; border-top: 1px solid #e6edf3; }.status-panel dl { display: grid; gap: 14px; margin: 0; padding: 14px; }.status-panel dl div { display: grid; gap: 5px; }.status-panel dt { color: #718096; font-size: 12px; }.status-panel dd { margin: 0; color: #24364b; font-size: 13px; overflow-wrap: anywhere; }:global(.dark) .admin-heading h2, :global(.dark) .admin-panel header h3, :global(.dark) .status-panel dd { color: #f4f8fc; }:global(.dark) .admin-panel { border-color: #2a4056; background: #142131; }:global(.dark) .admin-panel header, :global(.dark) .admin-panel footer { border-color: #27394f; }
@media (max-width: 1180px) { .settings-layout { grid-template-columns: 1fr; } } @media (max-width: 620px) { .number-grid { grid-template-columns: 1fr; }.admin-heading { align-items: flex-start; flex-direction: column; }.admin-panel footer { align-items: stretch; flex-direction: column-reverse; }.admin-panel footer :deep(.el-button) { margin: 0; } }
</style>
