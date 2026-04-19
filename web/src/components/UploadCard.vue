<script setup>
import { computed, ref } from 'vue'

const emit = defineEmits(['analysis-change'])

const grades = ['初一', '初二', '初三', '高一', '高二', '高三']
const subjects = ['数学', '物理', '化学', '英语']
const difficulties = ['低', '中', '难']

const fileInputRef = ref(null)
const pickedFiles = ref([])
const previewUrls = ref([])

const form = ref({
  grade: grades[0],
  subject: subjects[0],
  difficulty: difficulties[1],
  student_name: '',
  knowledge_points: [],
})

const kpInput = ref('')
const submitting = ref(false)

const uploadedMetaText = computed(() => {
  const n = pickedFiles.value.length
  return n ? `已选 ${n} 张（最多 10 张，单张 ≤10MB）` : '尚未选择图片'
})

function addKnowledgePoint() {
  const v = kpInput.value && kpInput.value.trim()
  if (v && !form.value.knowledge_points.includes(v)) {
    form.value.knowledge_points.push(v)
    kpInput.value = ''
  }
}

function revokePreviews() {
  for (const u of previewUrls.value) {
    if (u.startsWith('blob:')) URL.revokeObjectURL(u)
  }
  previewUrls.value = []
}

function setFilesFromFileList(fileList) {
  const arr = Array.from(fileList || []).filter((f) => f.type.startsWith('image/')).slice(0, 10)
  revokePreviews()
  pickedFiles.value = arr
  previewUrls.value = arr.map((f) => URL.createObjectURL(f))
  emit('analysis-change', { pageCount: arr.length })
}

function triggerFilePicker() {
  fileInputRef.value?.click()
}

function onFileChange(e) {
  const input = e.target
  const files = input.files
  if (!files || files.length === 0) return
  setFilesFromFileList(files)
  input.value = ''
}

function onDrop(e) {
  e.preventDefault()
  const dt = e.dataTransfer
  if (!dt?.files?.length) return
  setFilesFromFileList(dt.files)
}

function reset() {
  revokePreviews()
  pickedFiles.value = []
  previewUrls.value = []
  form.value.student_name = ''
  form.value.knowledge_points = []
  emit('analysis-change', { pageCount: 0 })
}

async function submitGrading() {
  if (!pickedFiles.value.length) {
    emit('analysis-change', { error: '请至少选择一张试卷图片', data: null })
    return
  }

  submitting.value = true
  emit('analysis-change', { error: null, data: null, loading: true })

  const fd = new FormData()
  for (const f of pickedFiles.value) {
    fd.append('files', f)
  }
  fd.append('grade', form.value.grade)
  fd.append('subject', form.value.subject)
  fd.append('difficulty', form.value.difficulty)
  const name = form.value.student_name.trim()
  if (name) fd.append('student_name', name)
  if (form.value.knowledge_points.length) {
    fd.append('knowledge_points_json', JSON.stringify(form.value.knowledge_points))
  }

  try {
    const resp = await fetch('/api/grading/analyze', {
      method: 'POST',
      body: fd,
    })
    if (!resp.ok) {
      let msg = `HTTP ${resp.status}`
      try {
        const errBody = await resp.json()
        const d = errBody?.detail
        if (typeof d === 'string') msg = d
        else if (d && typeof d === 'object') {
          msg = d.message || msg
          if (d.validation_error) msg = `${msg}：${d.validation_error}`
        }
      } catch {
        /* ignore */
      }
      emit('analysis-change', { error: msg, data: null, loading: false })
      return
    }
    const data = await resp.json()
    emit('analysis-change', { error: null, data, loading: false, pageCount: pickedFiles.value.length })
  } catch (e) {
    emit('analysis-change', {
      error: e?.message || String(e),
      data: null,
      loading: false,
    })
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <section class="card uploadCard">
    <div class="card__header">
      <div class="card__title">上传学生试卷（支持多张）</div>
      <div class="card__sub">
        支持 JPG/PNG，单张不超过 <span class="strong">10MB</span>；题类为单选/填空，每题 4 分
      </div>
    </div>

    <div class="uploadForm">
      <div class="uploadForm__row">
        <div class="uploadForm__field">
          <label class="uploadForm__label">年级</label>
          <select v-model="form.grade" class="uploadForm__input">
            <option v-for="g in grades" :key="g" :value="g">{{ g }}</option>
          </select>
        </div>
        <div class="uploadForm__field">
          <label class="uploadForm__label">科目</label>
          <select v-model="form.subject" class="uploadForm__input">
            <option v-for="s in subjects" :key="s" :value="s">{{ s }}</option>
          </select>
        </div>
        <div class="uploadForm__field">
          <label class="uploadForm__label">难度</label>
          <div class="uploadForm__radios">
            <label v-for="d in difficulties" :key="d" class="uploadForm__radio">
              <input v-model="form.difficulty" type="radio" :value="d" />
              {{ d }}
            </label>
          </div>
        </div>
      </div>
      <div class="uploadForm__row">
        <div class="uploadForm__field uploadForm__field--grow">
          <label class="uploadForm__label">学生姓名（可选）</label>
          <input v-model="form.student_name" class="uploadForm__input" placeholder="未填则尝试从卷面识别" />
        </div>
      </div>
      <div class="uploadForm__row">
        <div class="uploadForm__field uploadForm__field--grow">
          <label class="uploadForm__label">知识点（可选）</label>
          <div class="uploadForm__kpRow">
            <input v-model="kpInput" class="uploadForm__input" placeholder="输入后点击添加" @keyup.enter="addKnowledgePoint" />
            <button type="button" class="btn btnPrimary btnSm" @click="addKnowledgePoint">添加</button>
          </div>
          <div class="uploadForm__tags">
            <span v-for="(kp, idx) in form.knowledge_points" :key="kp" class="uploadForm__tag">
              {{ kp }}
              <button type="button" class="uploadForm__tagX" @click="form.knowledge_points.splice(idx, 1)">×</button>
            </span>
          </div>
        </div>
      </div>
    </div>

    <div class="uploadZone" @dragover.prevent @drop="onDrop">
      <div class="uploadZone__left">
        <div class="uploadZone__icon" aria-hidden="true">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"
            stroke-linejoin="round">
            <path d="M12 16V4" />
            <path d="M6 10l6-6 6 6" />
            <path d="M20 20H4" />
          </svg>
        </div>
      </div>

      <div class="uploadZone__center">
        <div class="uploadZone__mainText">点击选择图片</div>
        <div class="uploadZone__subText">或拖拽图片到此处</div>
      </div>

      <div class="uploadZone__actions">
        <button class="btn btnPrimary btnSm" type="button" @click="triggerFilePicker">选择文件</button>
        <button class="btn btnGhost btnSm" type="button" :disabled="submitting" @click="submitGrading">
          {{ submitting ? '阅卷中…' : '开始阅卷' }}
        </button>
      </div>

      <input
        ref="fileInputRef"
        class="srOnly"
        type="file"
        accept="image/*"
        multiple
        @change="onFileChange"
      />
    </div>

    <div class="uploadRow">
      <div class="uploadRow__meta">{{ uploadedMetaText }}</div>
      <button class="btn btnGhost btnSm" type="button" @click="reset">重置</button>
    </div>

    <div class="thumbGrid">
      <div v-for="(item, idx) in previewUrls.slice(0, 6)" :key="idx" class="thumb">
        <img :src="item" :alt="pickedFiles[idx]?.name || 'page'" class="thumb__img" />
        <div class="thumb__name">{{ pickedFiles[idx]?.name }}</div>
      </div>
    </div>

    <div class="uploadHint">
      <span class="uploadHint__dot">i</span>
      填写年级、科目、难度后选择试卷图片，点击「开始阅卷」调用大模型分析与评分
    </div>
  </section>
</template>

<style scoped>
.uploadForm {
  padding: 0 20px 12px;
}
.uploadForm__row {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 12px;
}
.uploadForm__field {
  flex: 1;
  min-width: 140px;
}
.uploadForm__field--grow {
  flex: 1 1 100%;
}
.uploadForm__label {
  display: block;
  font-size: 13px;
  font-weight: 500;
  color: var(--text);
  margin-bottom: 4px;
}
.uploadForm__input {
  width: 100%;
  box-sizing: border-box;
  padding: 8px 10px;
  border: 1px solid var(--border);
  border-radius: 8px;
  font-size: 14px;
  background: #fff;
}
.uploadForm__radios {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  align-items: center;
  min-height: 36px;
}
.uploadForm__radio {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  cursor: pointer;
}
.uploadForm__kpRow {
  display: flex;
  gap: 8px;
}
.uploadForm__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}
.uploadForm__tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  background: #eef2ff;
  color: #4f46e5;
  padding: 4px 8px;
  border-radius: 16px;
  font-size: 12px;
}
.uploadForm__tagX {
  background: none;
  border: none;
  color: #4f46e5;
  cursor: pointer;
  font-size: 14px;
  line-height: 1;
}
.card__header .card__sub {
  margin-top: 4px;
}
</style>
