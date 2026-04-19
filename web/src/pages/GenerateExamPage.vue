<script setup>
import { ref, reactive } from 'vue'

const grades = ['初一', '初二', '初三','高一', '高二', '高三']
const subjects = ['数学', '物理', '化学', '英语']
const difficulties = ['低', '中', '难']

const form = reactive({
  title: 'AI 生成试卷',
  grade: grades[0],
  subject: subjects[0],
  knowledge_points: [],
  difficulty: difficulties[1],
  single_choice_count: 5,
  fill_blank_count: 3,
})

const kpInput = ref('')
const loading = ref(false)
const error = ref(null)
const result = ref(null)

function addKnowledgePoint() {
  const v = kpInput.value && kpInput.value.trim()
  if (v && !form.knowledge_points.includes(v)) {
    form.knowledge_points.push(v)
    kpInput.value = ''
  }
}

async function generate() {
  error.value = null
  result.value = null
  if (!form.knowledge_points.length) {
    error.value = '请至少添加一个知识点'
    return
  }
  const payload = {
    grade: form.grade,
    subject: form.subject,
    knowledge_points: form.knowledge_points,
    difficulty: form.difficulty,
    question_type_requirements: {
      '单选题': form.single_choice_count,
      '填空题': form.fill_blank_count,
    },
  }

  loading.value = true
  try {
    const resp = await fetch('/api/exams/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
    if (!resp.ok) {
      const errBody = await resp.json().catch(() => null)
      throw new Error(errBody?.detail || `HTTP ${resp.status}`)
    }
    const data = await resp.json()
    result.value = data
  } catch (e) {
    error.value = e.message || String(e)
  } finally {
    loading.value = false
  }
}

function downloadPdf(mode) {
  if (!result.value) return
  const id = result.value.exam_id
  const url = `/api/exams/${id}/pdf?mode=${mode}`
  window.open(url, '_blank')
}

function printPdf(mode) {
  if (!result.value) return
  const id = result.value.exam_id
  const url = `/api/exams/${id}/pdf?mode=${mode}`
  
  // 创建 iframe 用于打印 PDF
  const iframe = document.createElement('iframe')
  iframe.style.display = 'none'
  iframe.src = url
  document.body.appendChild(iframe)
  
  // 等待 iframe 加载完成后触发打印
  iframe.onload = () => {
    iframe.contentWindow.focus()
    iframe.contentWindow.print()
    // 打印完成后移除 iframe
    setTimeout(() => {
      document.body.removeChild(iframe)
    }, 1000)
  }
}
</script>

<template>
  <div class="dashboard">
    <div class="dashboard__mainGrid">
      <div class="dashboard__stack">
        <section class="card generateCard">
          <div class="card__header">
            <div class="card__title">生成试卷</div>
            <div class="card__sub">AI 自动生成试卷，支持多种题型和难度</div>
          </div>

          <div class="generateForm">
            <div class="formRow">
              <div class="formField">
                <label class="formLabel">试卷标题</label>
                <input v-model="form.title" class="formInput" />
              </div>
            </div>

            <div class="formRow">
              <div class="formField">
                <label class="formLabel">年级</label>
                <select v-model="form.grade" class="formSelect">
                  <option v-for="g in grades" :key="g" :value="g">{{ g }}</option>
                </select>
              </div>
              <div class="formField">
                <label class="formLabel">科目</label>
                <select v-model="form.subject" class="formSelect">
                  <option v-for="s in subjects" :key="s" :value="s">{{ s }}</option>
                </select>
              </div>
              <div class="formField">
                <label class="formLabel">难度</label>
                <div class="radioGroup">
                  <label v-for="d in difficulties" :key="d" class="radioLabel">
                    <input type="radio" :value="d" v-model="form.difficulty" class="radioInput" /> {{ d }}
                  </label>
                </div>
              </div>
            </div>

            <div class="formRow">
              <div class="formField">
                <label class="formLabel">知识点</label>
                <div class="kpInputGroup">
                  <input v-model="kpInput" class="formInput" placeholder="输入知识点后点击添加" />
                  <button type="button" class="btn btnPrimary btnSm" @click="addKnowledgePoint">添加</button>
                </div>
                <div class="kpTags">
                  <span class="kpTag" v-for="(kp, idx) in form.knowledge_points" :key="kp">
                    {{ kp }}
                    <button @click="form.knowledge_points.splice(idx,1)" class="kpTagRemove">×</button>
                  </span>
                </div>
              </div>
            </div>

            <div class="formRow">
              <div class="formField">
                <label class="formLabel">单选题数量</label>
                <input type="number" v-model.number="form.single_choice_count" class="formInput" min="0" />
              </div>
              <div class="formField">
                <label class="formLabel">填空题数量</label>
                <input type="number" v-model.number="form.fill_blank_count" class="formInput" min="0" />
              </div>
            </div>

            <div class="formActions">
              <button class="btn btnPrimary btnSm" @click="generate" :disabled="loading">
                {{ loading ? '生成中...' : '生成试卷' }}
              </button>
            </div>

            <div class="message error" v-if="error">{{ error }}</div>
            <div class="message success" v-if="result">生成成功：试卷ID {{ result.exam_id }}</div>
          </div>
        </section>

        <section class="card previewCard" v-if="result">
          <div class="card__header">
            <div class="card__title">试卷预览</div>
            <div class="card__actions">
              <button class="btn btnPrimary btnSm" @click="downloadPdf('student')">导出学生卷PDF</button>
              <button class="btn btnPrimary btnSm" @click="downloadPdf('teacher')">导出教师卷PDF</button>
              <!--
              <button class="btn btnGhost btnSm" @click="printPdf('student')">打印学生卷</button>
              <button class="btn btnGhost btnSm" @click="printPdf('teacher')">打印教师卷</button>
              -->
            </div>
          </div>

          <div class="previewContent">
            <div v-if="result.exam && result.exam.questions">
              <div v-for="q in result.exam.questions" :key="q.question_no" class="question">
                <div class="qNo">{{ q.question_no }}. ({{ q.question_type }})</div>
                <div class="qText">{{ q.question_text }}</div>
                <ul v-if="q.options && q.options.length" class="qOptions">
                  <li v-for="opt in q.options" :key="opt.option_key">{{ opt.content }}</li>
                </ul>
              </div>
            </div>
            <div v-else>暂无题目预览。</div>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>

<style scoped>
.dashboard {
  padding: 16px;
}

.dashboard__mainGrid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 16px;
}

.dashboard__stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.card {
  background: var(--card);
  border-radius: 12px;
  box-shadow: var(--shadow);
  overflow: hidden;
}

.card__header {
  padding: 20px 20px 16px;
  border-bottom: 1px solid var(--border);
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
}

.card__title {
  font-size: 18px;
  font-weight: 600;
  color: var(--text);
}

.card__sub {
  font-size: 14px;
  color: var(--muted);
  margin-top: 4px;
}

.card__actions {
  display: flex;
  gap: 8px;
}

.generateForm {
  padding: 20px;
}

.formRow {
  display: flex;
  gap: 16px;
  margin-bottom: 16px;
  align-items: flex-end;
}

.formField {
  flex: 1;
}

.formLabel {
  display: block;
  font-size: 14px;
  font-weight: 500;
  color: var(--text);
  margin-bottom: 6px;
}

.formInput,
.formSelect {
  width: 100%;
  padding: 8px 12px;
  border: 1px solid var(--border);
  border-radius: 6px;
  font-size: 14px;
  background: #fff;
}

.formSelect {
  height: 36px;
}

.radioGroup {
  display: flex;
  gap: 12px;
}

.radioLabel {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 14px;
  cursor: pointer;
}

.radioInput {
  margin: 0;
}

.kpInputGroup {
  display: flex;
  gap: 8px;
  margin-bottom: 8px;
}

.kpTags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.kpTag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  background: #eef2ff;
  color: #4f46e5;
  padding: 4px 8px;
  border-radius: 16px;
  font-size: 12px;
}

.kpTagRemove {
  background: none;
  border: none;
  color: #4f46e5;
  cursor: pointer;
  font-size: 14px;
  line-height: 1;
}

.formActions {
  margin-top: 20px;
}

.btn {
  padding: 8px 16px;
  border-radius: 6px;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  border: none;
  transition: all 0.2s;
}

.btnPrimary {
  background: var(--blue);
  color: #fff;
}

.btnPrimary:hover {
  background: var(--blue2);
}

.btnGhost {
  background: transparent;
  color: var(--text);
  border: 1px solid var(--border);
}

.btnGhost:hover {
  background: #f9fafb;
}

.btnSm {
  padding: 6px 12px;
  font-size: 12px;
}

.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.message {
  margin-top: 12px;
  padding: 8px 12px;
  border-radius: 6px;
  font-size: 14px;
}

.message.error {
  background: #fef2f2;
  color: #dc2626;
}

.message.success {
  background: #f0fdf4;
  color: #16a34a;
}

.previewContent {
  padding: 20px;
  max-height: 400px;
  overflow-y: auto;
}

.question {
  margin-bottom: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border);
}

.qNo {
  font-weight: 600;
  color: var(--text);
  margin-bottom: 4px;
}

.qText {
  margin-bottom: 8px;
  line-height: 1.5;
}

.qOptions {
  margin: 0;
  padding-left: 16px;
}

.qOptions li {
  margin-bottom: 4px;
  line-height: 1.4;
}
</style>
