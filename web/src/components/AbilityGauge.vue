<script setup>
import { computed } from 'vue'

const props = defineProps({
  value: {
    type: Number,
    required: true
  },
  max: {
    type: Number,
    required: true
  },
  label: {
    type: String,
    default: ''
  }
})

const clamped = computed(() => {
  const max = Math.max(1, props.max)
  return Math.min(max, Math.max(0, props.value))
})

const percent = computed(() => (clamped.value / Math.max(1, props.max)) * 100)

// We draw a half circle arc (180deg).
const r = 58
const arcLen = Math.PI * r

const dashoffset = computed(() => arcLen * (1 - percent.value / 100))
</script>

<template>
  <div class="abilityGauge" :aria-label="label ?? '能力维度得分'">
    <svg width="180" height="96" viewBox="0 0 180 96" class="abilityGauge__svg">
      <path
        d="M 22 78 A 58 58 0 0 1 158 78"
        fill="none"
        stroke="rgba(47, 116, 255, 0.12)"
        stroke-width="14"
        stroke-linecap="round"
      />
      <path
        d="M 22 78 A 58 58 0 0 1 158 78"
        fill="none"
        stroke="#2f74ff"
        stroke-width="14"
        stroke-linecap="round"
        :stroke-dasharray="arcLen"
        :stroke-dashoffset="dashoffset"
      />
    </svg>

    <div class="abilityGauge__value">
      <div class="abilityGauge__big">{{ Math.round(clamped) }}</div>
      <div class="abilityGauge__small">/ {{ max }}</div>
    </div>

    <div v-if="label" class="abilityGauge__label">{{ label }}</div>
  </div>
</template>

