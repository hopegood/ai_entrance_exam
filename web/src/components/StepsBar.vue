<script setup>
const steps = [
  { key: 's1', label: '识别试卷', state: 'done' },
  { key: 's2', label: '批改评分', state: 'done' },
  { key: 's3', label: '学习分析', state: 'doing' },
  { key: 's4', label: '生成报告', state: 'todo' }
]

const progress = 65
</script>

<template>
  <section class="stepsBar">
    <div class="stepsBar__head">
      <div class="stepsBar__title">AI正在自动分析中...</div>
      <div class="stepsBar__badge">处理中</div>
    </div>
    <div class="stepsBar__row">
      <div v-for="(s, idx) in steps" :key="s.key" class="stepNode" :class="`is-${s.state}`">
        <div class="stepNode__circle" aria-hidden="true">
          <svg v-if="s.state === 'done'" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3"
            stroke-linecap="round" stroke-linejoin="round">
            <path d="M20 6L9 17l-5-5" />
          </svg>
          <div v-else-if="s.state === 'doing'" class="stepNode__spinner" />
          <div v-else class="stepNode__dot" />
        </div>
        <div class="stepNode__label">{{ s.label }}</div>
        <div v-if="idx < steps.length - 1" class="stepNode__connector" aria-hidden="true" />
      </div>
    </div>

    <div class="stepsBar__progressRow">
      <div class="progressLine">
        <div class="progressLine__fill" :style="{ width: progress + '%' }" />
      </div>
      <div class="stepsBar__meta">
        <div class="muted">预计剩余时间：约30秒</div>
        <div class="muted">上传：2025-04-08 14:32:10</div>
      </div>
    </div>
  </section>
</template>

