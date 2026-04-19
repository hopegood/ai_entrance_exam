<script setup>
import { toRefs } from 'vue'
import Sidebar from './Sidebar.vue'

const props = defineProps({ current: { type: String, default: 'new' } })
const emit = defineEmits(['menu-select'])
const { current } = toRefs(props)
</script>

<template>
  <div class="adminShell">
    <Sidebar :currentKey="current" @menu-select="(k) => emit('menu-select', k)" />

    <div class="adminMain">
      <header class="adminHeader">
        <div class="adminHeader__title">新建诊断</div>
        <div class="adminHeader__right">
          <div class="adminHeader__bell" aria-label="通知">
            <span class="adminHeader__bellDot">8</span>
          </div>
          <div class="adminHeader__orgBadge">机构名字</div>
          <div class="adminHeader__user">
            <div class="adminHeader__avatar" aria-hidden="true" />
            <div class="adminHeader__userName">用户</div>
          </div>
        </div>
      </header>

      <main class="adminContent">
        <slot />
      </main>
    </div>
  </div>
</template>

