<template>
  <aside class="sidebar" :class="{ collapsed }">
    <div class="sidebar-logo">
      <div class="sidebar-mark">AI</div>
      <div v-if="!collapsed">
        <strong>ColpoScreen</strong>
        <span>医疗筛查平台</span>
      </div>
    </div>

    <nav class="menu-list" aria-label="主导航">
      <el-tooltip v-for="item in visibleItems" :key="item.key" :content="item.label" :disabled="!collapsed" placement="right">
        <button
          class="menu-item"
          :class="{ active: activePage === item.key }"
          type="button"
          :aria-label="item.label"
          @click="$emit('navigate', item.key)"
        >
          <el-icon><component :is="item.icon" /></el-icon>
          <span v-if="!collapsed">{{ item.label }}</span>
        </button>
      </el-tooltip>
    </nav>
  </aside>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  activePage: { type: String, required: true },
  collapsed: Boolean,
  items: { type: Array, required: true },
  role: { type: String, required: true }
})

defineEmits(['navigate'])

const visibleItems = computed(() => props.items.filter((item) => item.roles.includes(props.role)))
</script>
