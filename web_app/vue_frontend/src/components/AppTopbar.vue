<template>
  <header class="topbar">
    <div class="topbar-left">
      <el-tooltip :content="collapsed ? '展开导航' : '收起导航'" placement="bottom">
        <el-button :icon="collapsed ? Expand : Fold" circle aria-label="切换导航" @click="$emit('toggle-sidebar')" />
      </el-tooltip>
      <div>
        <h1>{{ pageTitle }}</h1>
        <p>首页 / {{ pageTitle }}</p>
      </div>
    </div>

    <div class="topbar-actions">
      <div
        class="model-status-pill"
        :class="{ online: modelOnline }"
        :aria-label="`推理模型状态：${modelStatusText}`"
      >
        <span class="status-dot" aria-hidden="true"></span>
        <span>{{ modelStatusText }}</span>
        <small v-if="modelOnline">{{ modelDeviceLabel }}</small>
      </div>
      <span v-if="modelOnline && modelCheckpointName" class="model-status-detail" :title="modelCheckpointName">
        {{ modelCheckpointName }}
      </span>
      <el-tooltip :content="isDark ? '切换至浅色主题' : '切换至深色主题'" placement="bottom">
        <el-button :icon="isDark ? Sunny : Moon" circle aria-label="切换主题" @click="$emit('toggle-theme')" />
      </el-tooltip>
      <el-tooltip content="帮助" placement="bottom">
        <el-button :icon="QuestionFilled" circle aria-label="帮助" @click="$emit('show-help')" />
      </el-tooltip>
      <el-dropdown>
        <button class="user-entry" type="button">
          <el-avatar :size="32">{{ role === 'admin' ? '管' : '医' }}</el-avatar>
          <span>{{ profile?.displayName || (role === 'admin' ? '系统管理员' : '医护用户') }}</span>
        </button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item @click="$emit('navigate', 'profile')">个人中心</el-dropdown-item>
            <el-dropdown-item divided @click="$emit('logout')">退出登录</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>
  </header>
</template>

<script setup>
import { computed } from 'vue'
import { Expand, Fold, Moon, QuestionFilled, Sunny } from '@element-plus/icons-vue'

const props = defineProps({
  collapsed: Boolean,
  isDark: Boolean,
  modelHealth: { type: Object, default: null },
  modelOnline: Boolean,
  pageTitle: { type: String, required: true },
  profile: { type: Object, default: null },
  role: { type: String, required: true }
})

defineEmits(['logout', 'navigate', 'show-help', 'toggle-sidebar', 'toggle-theme'])

const modelCheckpointName = computed(() => props.modelHealth?.checkpoint_name ?? '')
const modelDeviceLabel = computed(() => {
  const device = String(props.modelHealth?.inference_device ?? '').toLowerCase()
  if (device.includes('cuda')) return 'CUDA'
  if (device.includes('cpu')) return 'CPU'
  return 'READY'
})
const modelStatusText = computed(() => (props.modelOnline ? '模型已连接' : '后端未启动'))
</script>
