<template>
  <div class="help-preview">
    <el-skeleton v-if="loading" :rows="8" animated />
    <div v-else-if="error" class="preview-error">
      <p>{{ error }}</p>
      <el-button size="small" type="primary" plain @click="load">重试</el-button>
    </div>
    <article v-else-if="doc" class="help-article">
      <div class="help-article-head">
        <h2>{{ doc.title }}</h2>
        <p v-if="doc.summary" class="help-summary">{{ doc.summary }}</p>
      </div>
      <div class="agent-markdown" v-html="html" @click="onClick" />
    </article>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { helpApi } from '@/api'
import { renderHelpMarkdown } from '@/utils/markdown'

const props = defineProps<{ slug: string }>()
const router = useRouter()
const loading = ref(false)
const error = ref('')
const doc = ref<any>(null)

const html = computed(() => (doc.value ? renderHelpMarkdown(doc.value.content || '') : ''))

async function load() {
  if (!props.slug) return
  loading.value = true
  error.value = ''
  try {
    doc.value = await helpApi.get(props.slug)
  } catch (e: any) {
    error.value = e?.message || '加载帮助文档失败'
  } finally {
    loading.value = false
  }
}

function onClick(e: MouseEvent) {
  const a = (e.target as HTMLElement).closest('a')
  if (!a) return
  const href = a.getAttribute('href') || ''
  if (href.startsWith('/help/')) {
    e.preventDefault()
    router.push(href)
  }
}

watch(() => props.slug, load, { immediate: true })
</script>

<style scoped>
.help-preview {
  padding: 16px 18px 28px;
}
.help-article {
  background: #fff;
  border: 1px solid var(--border-color);
  border-radius: 12px;
  padding: 18px 20px;
}
.help-article-head {
  border-bottom: 1px solid #eef0f6;
  margin-bottom: 12px;
  padding-bottom: 10px;
}
.help-article-head h2 {
  margin: 0 0 6px;
  font-size: 19px;
}
.help-summary {
  margin: 0;
  font-size: 13px;
  color: var(--text-sub);
}
.preview-error {
  text-align: center;
  padding: 30px 10px;
  color: #b91c1c;
  font-size: 13px;
}
</style>
