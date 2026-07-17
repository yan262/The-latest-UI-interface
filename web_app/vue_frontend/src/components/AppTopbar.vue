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
      <el-tag :type="modelOnline ? 'success' : 'info'" effect="light">
        {{ modelOnline ? '模型服务在线' : '模型服务待连接' }}
      </el-tag>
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
import { Expand, Fold, Moon, QuestionFilled, Sunny } from '@element-plus/icons-vue'

defineProps({
  collapsed: Boolean,
  isDark: Boolean,
  modelOnline: Boolean,
  pageTitle: { type: String, required: true },
  profile: { type: Object, default: null },
  role: { type: String, required: true }
})

defineEmits(['logout', 'navigate', 'show-help', 'toggle-sidebar', 'toggle-theme'])
</script>
