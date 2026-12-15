<template>
  <div class="webpage-preview">
    <el-skeleton v-if="loading" :rows="8" animated />
    <div v-else-if="error" class="preview-error">
      <p>{{ error }}</p>
      <el-button size="small" type="primary" plain @click="load">重试</el-button>
    </div>
    <iframe
      v-else
      class="webpage-frame"
      :srcdoc="html"
      sandbox="allow-scripts allow-forms allow-popups allow-modals"
      referrerpolicy="no-referrer"
      title="网页预览"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import http from '@/api/http'

const props = defineProps<{ surveyId: number }>()
const loading = ref(false)
const error = ref('')
const html = ref('')

async function load() {
  if (!props.surveyId) return
  loading.value = true
  error.value = ''
  try {
    const resp = await http.get(`/surveys/${props.surveyId}/page`)
    const data = resp.data || {}
    html.value = data.html ?? data.html_content ?? (typeof data === 'string' ? data : '')
  } catch (e: any) {
    error.value = e?.message || '加载网页内容失败'
  } finally {
    loading.value = false
  }
}

watch(() => props.surveyId, load, { immediate: true })
</script>

<style scoped>
.webpage-preview {
  flex: 1;
  height: 100%;
  min-height: 0;
  padding: 12px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.webpage-frame {
  width: 100%;
  flex: 1;
  height: 100%;
  min-height: 0;
  border: 1px solid var(--border-color);
  border-radius: 12px;
  background: #fff;
  display: block;
}
.preview-error {
  text-align: center;
  padding: 30px 10px;
  color: #b91c1c;
  font-size: 13px;
}
</style>
