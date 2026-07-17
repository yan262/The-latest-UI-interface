<template>
  <section class="placeholder-view">
    <h2>{{ title }}</h2>
    <p>{{ content.description }}</p>
    <div class="placeholder-panel">
      <h3>功能将在后续任务中交付</h3>
      <ul>
        <li v-for="item in content.items" :key="item">{{ item }}</li>
      </ul>
    </div>
  </section>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  pageKey: { type: String, required: true },
  title: { type: String, required: true }
})

const pageContent = {
  workbench: {
    description: '聚焦高频筛查操作、个人数据概览与近期记录。',
    items: ['工作概览与待办提醒', '快捷进入 AI 智能筛查', '近期筛查记录摘要']
  },
  records: {
    description: '查看、筛选并追踪个人筛查记录。',
    items: ['按患者与结果筛选记录', '查看诊断结果与推理信息', '导出科研演示数据']
  },
  patient: {
    description: '维护患者档案和随访状态。',
    items: ['患者信息检索与录入', '筛查历史与随访追踪', '待复核患者提醒']
  },
  'admin-dashboard': {
    description: '汇总系统运行、用户和筛查数据。',
    items: ['筛查量与异常率统计', '用户活跃情况', '模型服务运行摘要']
  },
  'admin-user': {
    description: '管理账号、角色与使用状态。',
    items: ['账号列表与角色分配', '启用、停用与重置操作', '登录与使用状态']
  },
  'admin-model': {
    description: '管理模型版本、阈值与服务配置。',
    items: ['当前模型版本', '异常判定阈值', '模型调用统计']
  },
  'admin-log': {
    description: '保留登录、操作与筛查调用的审计记录。',
    items: ['登录审计事件', '系统操作记录', '筛查调用留痕']
  },
  profile: {
    description: '查看和维护当前登录用户的个人信息。',
    items: ['个人资料', '账户安全设置', '登录状态管理']
  }
}

const content = computed(() => pageContent[props.pageKey] ?? {
  description: '该功能正在整理为独立视图。',
  items: ['页面功能配置中']
})
</script>
