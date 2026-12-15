<template>
  <div class="thinking-block">
    <button type="button" class="thinking-head" :aria-expanded="open" @click="toggle">
      <span class="thinking-badge">🧠</span>
      <span class="thinking-title">{{ active ? '正在思考…' : '思考过程' }}</span>
      <span class="thinking-sub">{{ active ? `${block.text.length} 字` : `已深度思考（${block.text.length} 字）` }}</span>
      <span v-if="active" class="thinking-dots"><i /><i /><i /></span>
      <el-icon class="thinking-arrow" :class="{ open }"><ArrowRight /></el-icon>
    </button>
    <div v-show="open" class="thinking-body">{{ block.text }}</div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'

const props = defineProps<{
  block: { text: string; done?: boolean }
  active?: boolean
}>()

const open = ref(!!props.active)
const userToggled = ref(false)

watch(
  () => props.active,
  (val) => {
    if (val) {
      open.value = true
      userToggled.value = false
    }
  },
)

watch(
  () => props.block.done,
  (done) => {
    if (done && !userToggled.value) open.value = false
    if (done && props.active) open.value = true
  },
)

function toggle() {
  open.value = !open.value
  userToggled.value = true
}
</script>

<style scoped>
.thinking-block {
  margin: 6px 0 10px;
  border-radius: 10px;
  background: #f7f8fb;
  border: 1px solid #eef0f5;
}
.thinking-head {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 12px;
  border: none;
  background: transparent;
  cursor: pointer;
  color: #667085;
  font-size: 12px;
  text-align: left;
  border-radius: 10px;
}
.thinking-title {
  font-weight: 500;
  color: #5b6478;
}
.thinking-sub {
  color: #98a2b3;
  font-size: 11.5px;
}
.thinking-arrow {
  margin-left: auto;
  transition: transform 0.15s;
  font-size: 12px;
  color: #98a2b3;
}
.thinking-arrow.open {
  transform: rotate(90deg);
}
.thinking-dots {
  display: inline-flex;
  gap: 3px;
  margin-left: 2px;
}
.thinking-dots i {
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: var(--brand-500);
  animation: agent-blink 1.2s infinite ease-in-out;
}
.thinking-dots i:nth-child(2) {
  animation-delay: 0.2s;
}
.thinking-dots i:nth-child(3) {
  animation-delay: 0.4s;
}
@keyframes agent-blink {
  0%,
  80%,
  100% {
    opacity: 0.25;
  }
  40% {
    opacity: 1;
  }
}
.thinking-body {
  padding: 0 12px 10px 12px;
  font-size: 12px;
  line-height: 1.75;
  color: #667085;
  white-space: pre-wrap;
  word-break: break-word;
  max-height: 260px;
  overflow-y: auto;
}
@media (prefers-reduced-motion: reduce) {
  .thinking-dots i {
    animation: none;
  }
}
</style>
