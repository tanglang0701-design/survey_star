<template>
  <div class="agent-text-block">
    <div class="agent-markdown" v-html="html" @click="onClick" />
    <span v-if="streaming" class="stream-cursor" />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { renderAgentMarkdown } from '@/utils/markdown'

const props = defineProps<{
  text: string
  streaming?: boolean
}>()

const router = useRouter()
const html = computed(() => renderAgentMarkdown(props.text || ''))

function onClick(e: MouseEvent) {
  const target = (e.target as HTMLElement).closest('a')
  if (!target) return
  const href = target.getAttribute('href') || ''
  if (href.startsWith('/help/')) {
    e.preventDefault()
    router.push(href)
  }
}
</script>

<style scoped>
.agent-text-block {
  font-size: 14px;
  line-height: 1.75;
  color: var(--text-main);
  word-break: break-word;
  margin: 6px 0;
}
.stream-cursor {
  display: inline-block;
  width: 7px;
  height: 15px;
  margin-left: 2px;
  vertical-align: -2px;
  background: var(--brand-500);
  border-radius: 1px;
  animation: cursor-blink 1s steps(2, start) infinite;
}
@keyframes cursor-blink {
  0%,
  50% {
    opacity: 1;
  }
  50.01%,
  100% {
    opacity: 0;
  }
}
@media (prefers-reduced-motion: reduce) {
  .stream-cursor {
    animation: none;
  }
}
</style>

<style>
/* AI 助手 Markdown 公共样式（不加 scoped，供 v-html 内容使用） */
.agent-markdown h1 {
  font-size: 18px;
  font-weight: 600;
  margin: 14px 0 8px;
}
.agent-markdown h2 {
  font-size: 15.5px;
  font-weight: 600;
  margin: 16px 0 8px;
  padding-bottom: 6px;
  border-bottom: 1px solid #eef0f6;
}
.agent-markdown h3 {
  font-size: 14.5px;
  font-weight: 600;
  margin: 14px 0 6px;
}
.agent-markdown p {
  margin: 8px 0;
}
.agent-markdown ul,
.agent-markdown ol {
  margin: 8px 0;
  padding-left: 22px;
}
.agent-markdown li {
  margin: 4px 0;
}
.agent-markdown strong {
  color: #1f2430;
  font-weight: 600;
}
.agent-markdown a {
  color: var(--brand-600);
  text-decoration: underline;
  text-underline-offset: 2px;
}
.agent-markdown code {
  font-family: Consolas, 'Courier New', monospace;
  font-size: 13px;
  background: #f1f3f9;
  color: #c7254e;
  padding: 1px 5px;
  border-radius: 5px;
}
.agent-markdown pre {
  background: #1f2430;
  color: #e6e9f2;
  padding: 12px 14px;
  border-radius: 10px;
  overflow-x: auto;
  margin: 10px 0;
}
.agent-markdown pre code {
  background: transparent;
  color: inherit;
  padding: 0;
}
.agent-markdown table {
  width: 100%;
  border-collapse: collapse;
  margin: 10px 0;
  font-size: 13px;
  display: block;
  overflow-x: auto;
}
.agent-markdown th,
.agent-markdown td {
  border: 1px solid #e4e7f0;
  padding: 7px 9px;
  text-align: left;
  vertical-align: top;
}
.agent-markdown th {
  background: #f6f7fd;
  font-weight: 600;
  white-space: nowrap;
}
.agent-markdown blockquote {
  margin: 10px 0;
  padding: 8px 12px;
  border-left: 3px solid #a5aaf0;
  background: #f7f8ff;
  border-radius: 0 8px 8px 0;
  color: #4b5565;
  font-size: 13px;
}
</style>
