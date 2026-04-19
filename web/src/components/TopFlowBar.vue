<script setup>
const steps = [
  { key: 'u', title: '上传试卷', sub: '拍照或上传学生试卷图片', state: 'done' },
  { key: 'a', title: 'AI自动分析', sub: '识别题目、批改、分析', state: 'doing' },
  { key: 'r', title: '生成报告', sub: '学情分析与建议', state: 'todo' }
]
</script>

<template>
  <section class="card topFlow">
    <div class="topFlow__row">
      <div v-for="(s, idx) in steps" :key="s.key" class="topFlow__step">
        <div class="topFlow__icon" :class="`is-${s.state}`">
          <span v-if="s.state === 'done'">&#10003;</span>
          <span v-else-if="s.state === 'doing'">&#9711;</span>
          <span v-else>&#9675;</span>
        </div>
        <div>
          <div class="topFlow__title">{{ s.title }}</div>
          <div class="topFlow__sub">{{ s.sub }}</div>
        </div>
        <div v-if="idx < steps.length - 1" class="topFlow__arrow">&#8594;</div>
      </div>
    </div>
  </section>
</template>
