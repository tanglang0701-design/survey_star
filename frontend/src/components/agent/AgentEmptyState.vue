<template>
  <div class="empty-state">
    <div class="empty-inner">
      <div class="empty-logo">
        <img :src="agentLogo" alt="AI 助手" />
      </div>
      <h1 class="empty-title">今天想让 AI 助手做什么？</h1>
      <p class="empty-sub">答疑、创建问卷与考试、制作网页、分析答卷数据，一句话搞定</p>
      <div class="empty-composer" :class="{ focused }">
        <textarea
          ref="taRef"
          v-model="text"
          class="empty-input"
          placeholder="描述你的问题或需求，例如：帮我创建一份员工满意度问卷"
          rows="3"
          maxlength="4000"
          :disabled="disabled"
          @focus="focused = true"
          @blur="focused = false"
          @keydown="onKeydown"
          @compositionstart="composing = true"
          @compositionend="composing = false"
        />
        <div class="empty-bar">
          <span class="empty-hint">Enter 发送 · Shift+Enter 换行</span>
          <button type="button" class="empty-send" :disabled="!canSend" @click="send">
            <el-icon><Top /></el-icon>
          </button>
        </div>
      </div>
      <div v-if="insufficient" class="empty-points-warn">
        AI 点数不足，暂时无法发送，<router-link to="/account/ai-points">查看点数</router-link>
      </div>
      <div class="chips">
        <button v-for="c in chips" :key="c.label" type="button" class="chip" :disabled="disabled" @click="sendChip(c.prompt)">
          <span class="chip-icon">{{ c.icon }}</span>{{ c.label }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import agentLogo from '@/assets/agent-mascot.svg'

const props = defineProps<{ disabled?: boolean; insufficient?: boolean }>()
const emit = defineEmits<{ (e: 'send', text: string): void }>()

const text = ref('')
const focused = ref(false)
const composing = ref(false)

const chips = [
  { icon: '📋', label: '创建问卷', prompt: '帮我创建一份问卷，先问我几个关键问题再开始' },
  { icon: '📝', label: '创建考试', prompt: '帮我出一套考试试卷，先确认科目、题量、分值和及格线' },
  { icon: '🌐', label: '制作网页', prompt: '帮我做一个活动介绍网页（单文件 HTML）' },
  { icon: '📊', label: '数据分析', prompt: '查看我最近的问卷，并分析其中一份的统计结果' },
  { icon: '📈', label: '生成分析报告', prompt: '为我的某份问卷生成一份 AI 分析报告' },
  { icon: '❓', label: '使用帮助', prompt: '我该如何发布问卷并获取分享链接？' },
]

const canSend = computed(() => !props.disabled && !props.insufficient && !!text.value.trim())

function send() {
  if (!canSend.value) return
  const t = text.value.trim()
  text.value = ''
  emit('send', t)
}

function sendChip(prompt: string) {
  if (props.disabled || props.insufficient) return
  emit('send', prompt)
}

function onKeydown(e: KeyboardEvent) {
  if (e.key !== 'Enter' || e.shiftKey) return
  if (composing.value || e.isComposing) return
  e.preventDefault()
  send()
}
</script>

<style scoped>
.empty-state {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 28px 20px 44px;
  background: radial-gradient(900px 320px at 50% -40px, #f3f6ff 0%, rgba(243, 246, 255, 0) 75%);
}
.empty-inner {
  width: 100%;
  max-width: 760px;
  text-align: center;
}
.empty-logo {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 72px;
  height: 72px;
  border-radius: 22px;
  background: #fff;
  border: 1px solid #e4e9f7;
  box-shadow: 0 8px 24px rgba(37, 99, 235, 0.1);
}
.empty-logo img {
  width: 50px;
  height: 50px;
  display: block;
}
.empty-title {
  margin: 16px 0 8px;
  font-size: 26px;
  font-weight: 600;
  letter-spacing: -0.3px;
  color: #1d2433;
}
.empty-sub {
  margin: 0 0 22px;
  color: #7a8599;
  font-size: 13.5px;
}
.empty-composer {
  max-width: 700px;
  margin: 0 auto;
  text-align: left;
  border: 1px solid #e1e6f1;
  border-radius: 16px;
  background: #fff;
  padding: 14px 14px 10px 16px;
  box-shadow: 0 8px 28px rgba(37, 99, 235, 0.07);
  transition: border-color 0.15s, box-shadow 0.15s;
}
.empty-composer.focused {
  border-color: #a5b4fc;
  box-shadow: 0 8px 28px rgba(84, 82, 214, 0.14);
}
.empty-input {
  width: 100%;
  border: none;
  outline: none;
  resize: none;
  background: transparent;
  font-family: inherit;
  font-size: 14px;
  line-height: 1.65;
  color: var(--text-main);
  min-height: 74px;
}
.empty-input::placeholder {
  color: #a3acbc;
}
.empty-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.empty-hint {
  font-size: 11.5px;
  color: #a8b0c0;
}
.empty-send {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  border: none;
  background: linear-gradient(135deg, #5452d6, #7c3aed);
  color: #fff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: opacity 0.15s;
}
.empty-send:disabled {
  background: #d7dbea;
  cursor: not-allowed;
}
.empty-points-warn {
  margin-top: 10px;
  font-size: 12.5px;
  color: #b91c1c;
}
.chips {
  margin-top: 18px;
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 6px;
}
.chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 30px;
  padding: 0 11px;
  border-radius: 999px;
  border: 1px solid #e2e7f1;
  background: #fff;
  color: #5b6478;
  font-size: 12px;
  font-weight: 400;
  cursor: pointer;
  transition: all 0.15s;
  white-space: nowrap;
}
.chip:hover:not(:disabled) {
  border-color: #a5b4fc;
  color: var(--brand-600);
  background: #f7f8ff;
  box-shadow: 0 2px 8px rgba(84, 82, 214, 0.08);
}
.chip:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
.chip-icon {
  font-size: 12px;
}
@media (max-width: 768px) {
  .empty-title {
    font-size: 21px;
  }
}
</style>
