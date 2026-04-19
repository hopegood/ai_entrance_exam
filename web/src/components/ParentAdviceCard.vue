<script setup>
import { computed } from 'vue'

const props = defineProps({
  text: { type: String, default: '' },
})

const body = computed(() => (props.text || '').trim())
</script>

<template>
  <section class="card adviceCard">
    <div class="adviceCard__title">家长沟通建议（可直接发送）</div>
    <div class="adviceCard__body">
      <template v-if="body">{{ body }}</template>
      <template v-else>
        提交阅卷后，将在此展示面向家长的沟通话术。
      </template>
    </div>
  </section>
</template>

<style scoped>
.adviceCard__body {
  white-space: pre-wrap;
}
</style>
