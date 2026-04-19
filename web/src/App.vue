<script setup>
import { ref } from 'vue'
import AdminLayout from './layout/AdminLayout.vue'
import DashboardPage from './pages/DashboardPage.vue'
import GenerateExamPage from './pages/GenerateExamPage.vue'

const current = ref('generate')
function handleMenuSelect(key) {
  current.value = key
}
</script>

<template>
  <AdminLayout :current="current" @menu-select="handleMenuSelect">
    <DashboardPage v-if="current === 'new'" />
    <GenerateExamPage v-else-if="current === 'generate'" />
  </AdminLayout>
</template>
