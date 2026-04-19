<script setup>
import { computed } from 'vue'
import AbilityGauge from './AbilityGauge.vue'

const props = defineProps({
  data: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  error: { type: String, default: null },
  pageCount: { type: Number, default: 0 },
})

const displayName = computed(() => {
  if (!props.data) return '—'
  return props.data.student_name || '（未识别姓名）'
})

const metaLine = computed(() => {
  if (!props.data) return '上传试卷后开始分析'
  const d = props.data
  return `${d.grade}｜${d.subject}｜难度 ${d.difficulty}`
})

const scoreGauge = computed(() => {
  if (!props.data) return { value: 0, max: 100 }
  const max = Math.max(1, Number(props.data.paper_total_score) || 1)
  const value = Math.min(max, Math.max(0, Number(props.data.student_score) || 0))
  return { value, max }
})

const dimList = computed(() => {
  if (!props.data?.knowledge_mastery?.length) return []
  return props.data.knowledge_mastery.map((k, i) => ({
    key: `k${i}-${k.name}`,
    name: k.name,
    percent: Math.min(100, Math.max(0, Number(k.percent) || 0)),
  }))
})

const top3 = computed(() => {
  if (!dimList.value.length) return []
  const sorted = [...dimList.value].sort((a, b) => a.percent - b.percent)
  return sorted.slice(0, 3).map((t, i) => ({
    rank: i + 1,
    title: t.name,
    score: `${t.percent}%`,
  }))
})

const nowText = computed(() => {
  const d = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
})

const recommendText = computed(() => {
  if (!props.data) return '提交阅卷后将根据得分与知识点给出分班建议。'
  return `综合得分 ${props.data.student_score} / ${props.data.paper_total_score}，建议关注错题对应知识点。`
})
</script>

<template>
  <section class="card analysisCard">
    <header class="analysisCard__header">
      <div class="analysisCard__title">学情分析报告</div>

      <div class="analysisCard__statusTabs">
        <span v-if="loading" class="tab is-active">分析中…</span>
        <span v-else-if="!error && data" class="tab is-active">分析完成</span>
      </div>

      <div class="analysisCard__actions">
        <button class="btn btnGhost btnSm" type="button" disabled title="敬请期待">下载PDF</button>
        <button class="btn btnPrimary btnSm" type="button" disabled title="敬请期待">发送通知</button>
      </div>
    </header>

    <div v-if="error" class="analysisCard__banner analysisCard__banner--err">{{ error }}</div>
    <div v-else-if="loading" class="analysisCard__banner">正在阅卷与生成报告，请稍候…</div>

    <div class="analysisCard__body">
      <div class="studentCard">
        <div class="studentCard__left">
          <div class="studentCard__row">
            <div class="avatar" aria-hidden="true" />
            <div>
              <div class="studentCard__name">{{ displayName }}</div>
              <div class="studentCard__meta">{{ metaLine }}</div>
            </div>
          </div>
        </div>
        <div class="studentCard__right">
          <div class="fact">诊断时间：{{ nowText }}</div>
          <div class="fact">试卷页数：{{ pageCount || '—' }} 页</div>
        </div>
      </div>

      <div class="analysisGrid">
        <div class="gaugeWrap">
          <AbilityGauge
            :value="data ? scoreGauge.value : 0"
            :max="data ? scoreGauge.max : 100"
            label="学生得分"
          />
          <div class="gaugeLevel">学生水平：{{ data?.student_true_level || '—' }}</div>
        </div>
        <div class="recommendCard">
          <div class="recommendCard__title">推荐班级</div>
          <div class="recommendCard__name">{{ data?.recommended_class || '—' }}</div>
          <div class="recommendCard__text">{{ recommendText }}</div>
        </div>
      </div>

      <div v-if="data?.learning_analysis_report" class="analysisSection">
        <div class="sectionTitle">报告正文</div>
        <div class="reportBody">{{ data.learning_analysis_report }}</div>
      </div>

      <div class="knowledgeSectionRow">
        <div class="analysisSection analysisSection--left">
          <div class="sectionTitle">知识点掌握情况</div>

          <div v-if="!dimList.length" class="analysisPlaceholder">暂无数据</div>
          <div v-else class="dimList">
            <div v-for="d in dimList" :key="d.key" class="dimRow">
              <div class="dimRow__left">
                <div class="dimName">{{ d.name }}</div>
                <div class="dimPct">{{ d.percent }}%</div>
              </div>
              <div class="dimRow__bar">
                <div class="dimRow__fill" :style="{ width: d.percent + '%' }" />
              </div>
            </div>
          </div>
        </div>

        <div class="analysisSection analysisSection--right">
          <div class="sectionTitle">薄弱知识点 TOP3</div>
          <div v-if="!top3.length" class="analysisPlaceholder">暂无数据</div>
          <div v-else class="top3List">
            <div v-for="t in top3" :key="t.rank" class="top3Item">
              <div class="top3Rank">{{ t.rank }}</div>
              <div class="top3Title">{{ t.title }}</div>
              <div class="top3Score">{{ t.score }}</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.analysisCard__banner {
  margin: 0 20px 12px;
  padding: 10px 12px;
  border-radius: 8px;
  background: #eff6ff;
  color: #1e40af;
  font-size: 14px;
}
.analysisCard__banner--err {
  background: #fef2f2;
  color: #b91c1c;
}
.analysisPlaceholder {
  font-size: 14px;
  color: var(--muted);
  padding: 8px 0;
}
.reportBody {
  white-space: pre-wrap;
  font-size: 14px;
  line-height: 1.6;
  color: var(--text);
  padding: 8px 0 4px;
}
.top3Rank {
  font-weight: 600;
  color: var(--blue);
  min-width: 1.5rem;
}
</style>
