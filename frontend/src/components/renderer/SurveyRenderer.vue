<template>
  <!-- 网页展示型 -->
  <div v-if="surveyType === 'webpage'" class="survey-webpage">
    <QuestionRenderer
      v-for="q in visibleQuestions"
      :key="getQKey(q)"
      :question="q"
    />
  </div>

  <!-- 问卷 / 考试 -->
  <div v-else class="survey-render">
    <div v-if="pages.length > 1" class="page-progress">
      <div class="flex-between">
        <span class="muted">第 {{ currentPage + 1 }} / {{ pages.length }} 页</span>
        <span class="muted">{{ progressPercent }}%</span>
      </div>
      <el-progress :percentage="progressPercent" :show-text="false" :stroke-width="6" class="mt-8" />
    </div>

    <div v-if="currentQuestions.length === 0" class="empty-tip muted">
      {{ preview ? '暂无可预览的题目，请先在左侧添加题目' : '问卷暂无题目' }}
    </div>

    <div :key="currentPage" class="page-questions">
      <div
        v-for="q in currentQuestions"
        :key="getQKey(q)"
        class="q-wrap"
        :class="{ 'is-block': STRUCTURAL_TYPES.has(q.type) }"
      >
        <QuestionRenderer
          :question="q"
          :index="answerIndex(q)"
          :model-value="answers[getQKey(q)]"
          :disabled="disabled"
          :show-score="surveyType === 'exam'"
          @update:model-value="(v: any) => setAnswer(q, v)"
        />
      </div>
    </div>

    <div class="page-actions">
      <el-button v-if="currentPage > 0" :disabled="disabled" @click="prevPage">
        <el-icon><ArrowLeft /></el-icon>上一页
      </el-button>
      <el-button v-if="!isLast" type="primary" :disabled="disabled" @click="nextPage">
        下一页<el-icon><ArrowRight /></el-icon>
      </el-button>
      <el-button
        v-if="isLast && !preview"
        type="primary"
        size="large"
        class="submit-btn"
        :loading="submitting"
        :disabled="disabled"
        @click="handleSubmit"
      >
        {{ surveyType === 'exam' ? '交 卷' : '提 交' }}
      </el-button>
      <el-tag v-if="preview && isLast" type="info" effect="plain">预览模式 · 不可提交</el-tag>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import type { Question, SurveyType } from '@/types'
import { NON_ANSWERABLE_TYPES, STRUCTURAL_TYPES, getQKey, isAnswerEmpty, stripHtml } from '@/utils/helpers'
import QuestionRenderer from './QuestionRenderer.vue'

const props = withDefaults(
  defineProps<{
    questions: Question[]
    surveyType: SurveyType
    disabled?: boolean
    preview?: boolean
    submitting?: boolean
  }>(),
  { disabled: false, preview: false, submitting: false },
)

const emit = defineEmits<{ (e: 'submit'): void }>()

const answers = defineModel<Record<string, any>>('answers', { default: () => ({}) })

const visibleQuestions = computed(() => (props.questions || []).filter((q) => !q.is_hidden))

const pages = computed<Question[][]>(() => {
  if (props.surveyType === 'webpage') return [visibleQuestions.value]
  const result: Question[][] = []
  let cur: Question[] = []
  for (const q of visibleQuestions.value) {
    if (q.type === 'page_break') {
      if (cur.length) {
        result.push(cur)
        cur = []
      }
    } else {
      cur.push(q)
    }
  }
  if (cur.length) result.push(cur)
  return result.length ? result : [[]]
})

const currentPage = ref(0)
watch(
  () => pages.value.length,
  (len) => {
    if (currentPage.value > len - 1) currentPage.value = Math.max(0, len - 1)
  },
)

const currentQuestions = computed(() => pages.value[currentPage.value] || [])
const isLast = computed(() => currentPage.value >= pages.value.length - 1)
const progressPercent = computed(() => {
  const total = pages.value.length || 1
  return Math.round(((currentPage.value + 1) / total) * 100)
})

function answerIndex(q: Question): string {
  if (NON_ANSWERABLE_TYPES.has(q.type)) return ''
  const all = visibleQuestions.value.filter((x) => !NON_ANSWERABLE_TYPES.has(x.type))
  const idx = all.findIndex((x) => getQKey(x) === getQKey(q))
  return idx >= 0 ? String(idx + 1) : ''
}

function setAnswer(q: Question, v: any) {
  const key = getQKey(q)
  if (v === undefined || v === null) delete answers.value[key]
  else answers.value[key] = v
}

function validateQuestions(qs: Question[]): string | null {
  for (const q of qs) {
    if (q.type === 'page_break' || q.type === 'paragraph') continue
    if (!q.required) continue
    if (isAnswerEmpty(q, answers.value[getQKey(q)])) {
      const name = stripHtml(q.title).slice(0, 20) || '题目'
      return `请完成必答题：「${name}」`
    }
  }
  return null
}

function nextPage() {
  const err = validateQuestions(currentQuestions.value)
  if (err) {
    ElMessage.warning(err)
    return
  }
  if (!isLast.value) currentPage.value += 1
}

function prevPage() {
  if (currentPage.value > 0) currentPage.value -= 1
}

function validateAll(): string | null {
  for (let i = 0; i < pages.value.length; i++) {
    const err = validateQuestions(pages.value[i])
    if (err) {
      currentPage.value = i
      return err
    }
  }
  return null
}

function handleSubmit() {
  const err = validateAll()
  if (err) {
    ElMessage.warning(err)
    return
  }
  emit('submit')
}

defineExpose({ validateAll, answers })
</script>

<style scoped>
.survey-render {
  width: 100%;
}
.page-progress {
  margin-bottom: 18px;
  font-size: 13px;
}
.mt-8 {
  margin-top: 6px;
}
.page-questions {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.q-wrap {
  background: #fff;
  border-radius: 16px;
  padding: 22px 24px;
  border: 1px solid rgba(230, 232, 240, 0.9);
  box-shadow: 0 2px 10px rgba(31, 36, 48, 0.04);
}
.q-wrap.is-block {
  background: transparent;
  border: none;
  box-shadow: none;
  padding: 0 6px;
}
.survey-render.preview .q-wrap,
:deep(.preview-mode) .q-wrap {
  box-shadow: none;
}
.page-actions {
  margin-top: 24px;
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
.submit-btn {
  min-width: 140px;
  font-weight: 600;
  background: linear-gradient(120deg, #5452d6, #7c3aed);
  border: none;
}
.empty-tip {
  text-align: center;
  padding: 48px 0;
  background: #fff;
  border-radius: 16px;
}
.survey-webpage {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
@media (max-width: 640px) {
  .q-wrap {
    padding: 16px 14px;
    border-radius: 14px;
  }
  .q-wrap.is-block {
    padding: 0 4px;
  }
}
</style>
