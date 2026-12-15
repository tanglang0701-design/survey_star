<template>
  <div class="survey-preview">
    <el-skeleton v-if="loading" :rows="8" animated />
    <div v-else-if="error" class="preview-error">
      <p>{{ error }}</p>
      <el-button size="small" type="primary" plain @click="load">重试</el-button>
    </div>
    <template v-else-if="detail">
      <div class="preview-header">
        <div class="preview-title-row">
          <h2>{{ detail.title }}</h2>
          <span class="status-tag" :class="detail.status">{{ statusLabel }}</span>
        </div>
        <p v-if="detail.description" class="preview-desc">{{ detail.description }}</p>
        <div v-if="detail.type === 'exam'" class="exam-meta">
          <span>题目数 {{ detail.questions?.length || 0 }}</span>
          <span>总分 {{ detail.total_score ?? '-' }}</span>
          <span v-if="detail.settings?.duration_minutes">限时 {{ detail.settings.duration_minutes }} 分钟</span>
          <span v-if="detail.settings?.pass_score">及格线 {{ detail.settings.pass_score }}</span>
        </div>
      </div>
      <div class="preview-body">
        <SurveyRenderer
          v-if="detail.questions && detail.questions.length"
          :questions="detail.questions"
          :survey-type="detail.type"
          preview
          disabled
        />
        <div v-else class="preview-empty">暂无题目</div>
      </div>
      <div class="preview-footnote">预览模式 · 不可提交</div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import http from '@/api/http'
import SurveyRenderer from '@/components/renderer/SurveyRenderer.vue'

const props = defineProps<{ surveyId: number }>()

const loading = ref(false)
const error = ref('')
const detail = ref<any>(null)

const STATUS_LABELS: Record<string, string> = { draft: '草稿', published: '已发布', closed: '已关闭' }
const statusLabel = computed(() => STATUS_LABELS[detail.value?.status] || detail.value?.status || '')

async function load() {
  if (!props.surveyId) return
  loading.value = true
  error.value = ''
  try {
    const resp = await http.get(`/surveys/${props.surveyId}`)
    detail.value = resp.data
  } catch (e: any) {
    error.value = e?.message || '加载问卷失败'
  } finally {
    loading.value = false
  }
}

watch(() => props.surveyId, load, { immediate: true })
</script>

<style scoped>
.survey-preview {
  padding: 16px 18px 26px;
}
.preview-header {
  background: #fff;
  border: 1px solid var(--border-color);
  border-radius: 14px;
  padding: 16px 18px;
  margin-bottom: 12px;
  box-shadow: 0 1px 4px rgba(31, 36, 48, 0.03);
}
.preview-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.preview-title-row h2 {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  line-height: 1.4;
}
.status-tag {
  font-size: 10.5px;
  padding: 2px 8px;
  border-radius: 999px;
  background: #eef2ff;
  color: #4f46e5;
}
.status-tag.published {
  background: #e8f8ee;
  color: #15803d;
}
.status-tag.closed {
  background: #f3f4f6;
  color: #6b7280;
}
.preview-desc {
  margin: 8px 0 0;
  font-size: 12.5px;
  color: var(--text-sub);
  line-height: 1.65;
}
.exam-meta {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: 8px;
  font-size: 11.5px;
  color: #667085;
}
.preview-body {
  background: #fff;
  border: 1px solid var(--border-color);
  border-radius: 14px;
  padding: 16px 18px;
  box-shadow: 0 1px 4px rgba(31, 36, 48, 0.03);
}
.preview-empty {
  text-align: center;
  color: #98a2b3;
  font-size: 13px;
  padding: 24px 0;
}
.preview-error {
  text-align: center;
  padding: 30px 10px;
  color: #b91c1c;
  font-size: 13px;
}
.preview-footnote {
  text-align: center;
  margin-top: 10px;
  font-size: 11.5px;
  color: #98a2b3;
}
.survey-preview :deep(.qr-title) {
  font-size: 14px;
  font-weight: 500;
  line-height: 1.55;
}
.survey-preview :deep(.qr-desc) {
  font-size: 12px;
}
.survey-preview :deep(.qr-index) {
  font-size: 12px;
}
.survey-preview :deep(.qr-score) {
  font-size: 11px;
  font-weight: 500;
}
</style>
