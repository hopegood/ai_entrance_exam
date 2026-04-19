<script setup>
import { toRefs } from 'vue'

const props = defineProps({
  currentKey: { type: String, default: 'generate' },
})
const emit = defineEmits(['menu-select'])

const { currentKey } = toRefs(props)

const menuItems = [
  { key: 'generate', label: '生成试卷', icon: 'file-text' },
  { key: 'new', label: '新建诊断', icon: 'plus' },
  { key: 'history', label: '历史记录', icon: 'history' },
  { key: 'students', label: '学生管理', icon: 'users' },
  { key: 'org', label: '机构管理', icon: 'org' },
  { key: 'stats', label: '数据统计', icon: 'chart' },

]

function iconPath(icon) {
  switch (icon) {
    case 'plus':
      return 'M12 5v14M5 12h14'
    case 'history':
      return 'M7 7h10M7 12h10M7 17h10'
    case 'users':
      return 'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 7a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm8 14v-2a3.5 3.5 0 0 0-3-3.45'
    case 'org':
      return 'M3 11l9-6 9 6v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V11Zm9-6v18'
    case 'chart':
      return 'M4 19V5M4 19h16M9 15l2-3 3 2 4-6'
    case 'file-text':
      return 'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z M14 2v6h6'
  }
}
</script>

<template>
  <aside class="sidebar">
    <div class="sidebar__brand">
      <div class="sidebar__logo">
        <span>AI</span>
      </div>
      <div class="sidebar__brandText">
        <div class="sidebar__brandTitle">AI入学诊断系统</div>
      </div>
    </div>

    <nav class="sidebar__nav">
      <div v-for="item in menuItems" :key="item.key" class="sidebar__item" :class="{ 'is-active': item.key === currentKey }" @click="emit('menu-select', item.key)">
        <svg class="sidebar__icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"
          stroke-linejoin="round">
          <path :d="iconPath(item.icon)" />
        </svg>
        <span class="sidebar__label">{{ item.label }}</span>
      </div>
    </nav>

    <div class="sidebar__footer">
      <div class="sidebarUser">
        <div class="sidebarUser__avatar" />
        <div>
          <div class="sidebarUser__name">王老师</div>
          <div class="sidebarUser__meta">机构管理员</div>
        </div>
      </div>
      <button class="sidebarLogout" type="button">退出登录</button>
    </div>
  </aside>
</template>

