<template>
  <div class="citation-list">
    <div class="citation-title"><el-icon><Link /></el-icon> 参考来源</div>
    <button
      v-for="(c, idx) in citations"
      :key="`${c.doc_id}-${c.section}-${idx}`"
      type="button"
      class="citation-card"
      @click="$emit('open', c)"
    >
      <div class="citation-head">
        <span class="citation-doc">{{ c.title }}</span>
        <span class="citation-section">{{ c.section }}</span>
      </div>
      <div v-if="c.snippet" class="citation-snippet">{{ c.snippet }}</div>
      <span class="citation-open" @click.stop="openNew(c)">在新窗口打开 ↗</span>
    </button>
  </div>
</template>

<script setup lang="ts">
import type { Citation } from '@/types/agent'

defineProps<{ citations: Citation[] }>()
defineEmits<{ (e: 'open', c: Citation): void }>()

function openNew(c: Citation) {
  const path = c.slug || `/help/${c.doc_id}`
  window.open(path, '_blank', 'noopener')
}
</script>

<style scoped>
.citation-list {
  margin: 12px 0 6px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.citation-title {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  color: #98a2b3;
  font-weight: 400;
}
.citation-card {
  display: block;
  text-align: left;
  width: 100%;
  padding: 9px 12px;
  background: #fafbfe;
  border: 1px solid #e8ebf5;
  border-radius: 10px;
  cursor: pointer;
  transition: all 0.15s;
  position: relative;
}
.citation-card:hover {
  border-color: #a5b4fc;
  background: #f5f7ff;
}
.citation-head {
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
}
.citation-doc {
  font-size: 12.5px;
  font-weight: 500;
  color: var(--brand-600);
}
.citation-section {
  font-size: 11.5px;
  color: #667085;
}
.citation-snippet {
  margin-top: 4px;
  font-size: 11.5px;
  color: #8a94a6;
  line-height: 1.55;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.citation-open {
  display: inline-block;
  margin-top: 4px;
  font-size: 11.5px;
  color: var(--brand-500);
}
</style>
