<template>
  <div class="composer-wrap">
    <div v-if="insufficientPoints" class="points-warning">
      <el-icon><WarningFilled /></el-icon>
      <span>AI 点数不足，暂时无法发送</span>
      <router-link to="/account/ai-points">查看点数</router-link>
    </div>
    <div class="composer" :class="{ disabled, focused: focused }">
      <textarea
        ref="taRef"
        class="composer-input"
        :value="modelValue"
        :placeholder="effectivePlaceholder"
        :disabled="disabled"
        rows="1"
        maxlength="4000"
        @input="onInput"
        @focus="focused = true"
        @blur="focused = false"
        @keydown="onKeydown"
        @compositionstart="composing = true"
        @compositionend="composing = false"
      />
      <div class="composer-bar">
        <span class="composer-hint">Enter 发送 · Shift+Enter 换行</span>
        <div class="composer-right">
          <span v-if="modelValue.length > 3500" class="char-count">{{ modelValue.length }}/4000</span>
          <button
            v-if="streaming"
            type="button"
            class="round-btn stop"
            :disabled="stopping"
            title="停止生成"
            @click="$emit('stop')"
          >
            <el-icon v-if="stopping" class="spin"><Loading /></el-icon>
            <span v-else class="stop-square" />
          </button>
          <button
            v-else
            type="button"
            class="round-btn send"
            :disabled="!canSend"
            title="发送"
            @click="submit"
          >
            <el-icon><Top /></el-icon>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'

const props = defineProps<{
  modelValue: string
  streaming?: boolean
  stopping?: boolean
  disabled?: boolean
  disabledPlaceholder?: string
  placeholder?: string
  insufficientPoints?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', v: string): void
  (e: 'send', text: string): void
  (e: 'stop'): void
}>()

const taRef = ref<HTMLTextAreaElement | null>(null)
const focused = ref(false)
const composing = ref(false)

const effectivePlaceholder = computed(() => {
  if (props.disabled && props.disabledPlaceholder) return props.disabledPlaceholder
  return props.placeholder || '继续对 AI 助手说…'
})

const canSend = computed(
  () =>
    !props.disabled &&
    !props.streaming &&
    !props.insufficientPoints &&
    !!props.modelValue.trim() &&
    props.modelValue.length <= 4000,
)

function autoResize() {
  const el = taRef.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = Math.min(Math.max(el.scrollHeight, 46), 168) + 'px'
}

watch(
  () => props.modelValue,
  async () => {
    await nextTick()
    autoResize()
  },
)

function onInput(e: Event) {
  const v = (e.target as HTMLTextAreaElement).value
  emit('update:modelValue', v)
}

function submit() {
  if (!canSend.value) return
  emit('send', props.modelValue.trim())
}

function onKeydown(e: KeyboardEvent) {
  if (e.key !== 'Enter') return
  if (e.shiftKey) return
  if (composing.value || e.isComposing) return
  e.preventDefault()
  submit()
}

defineExpose({
  focus() {
    taRef.value?.focus()
  },
  clear() {
    emit('update:modelValue', '')
  },
})
</script>

<style scoped>
.composer-wrap {
  padding: 8px 24px 4px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0) 0%, #fff 18%);
}
.points-warning {
  max-width: 840px;
  margin: 0 auto 8px;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 12px;
  border-radius: 10px;
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #b91c1c;
  font-size: 12.5px;
}
.points-warning a {
  margin-left: auto;
  color: var(--brand-600);
  font-weight: 500;
}
.composer {
  max-width: 840px;
  margin: 0 auto;
  border: 1px solid #e1e6f1;
  border-radius: 16px;
  background: #fff;
  box-shadow: 0 4px 18px rgba(31, 36, 48, 0.06);
  padding: 10px 12px 8px 16px;
  transition: border-color 0.15s, box-shadow 0.15s;
}
.composer.focused {
  border-color: #a5b4fc;
  box-shadow: 0 6px 22px rgba(84, 82, 214, 0.12);
}
.composer.disabled {
  background: #f7f8fc;
  box-shadow: none;
}
.composer-input {
  width: 100%;
  border: none;
  outline: none;
  resize: none;
  background: transparent;
  font-family: inherit;
  font-size: 14.5px;
  line-height: 1.65;
  color: var(--text-main);
  min-height: 48px;
  max-height: 168px;
  padding: 2px 0;
}
.composer-input::placeholder {
  color: #a3acbc;
}
.composer-input:disabled {
  color: #98a2b3;
  cursor: not-allowed;
}
.composer-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.composer-hint {
  font-size: 11.5px;
  color: #a8b0c0;
}
.composer-right {
  display: flex;
  align-items: center;
  gap: 8px;
}
.char-count {
  font-size: 11.5px;
  color: #98a2b3;
}
.round-btn {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  border: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.15s;
  color: #fff;
}
.round-btn.send {
  background: linear-gradient(135deg, #5452d6, #7c3aed);
  box-shadow: 0 2px 8px rgba(84, 82, 214, 0.28);
}
.round-btn.send:disabled {
  background: #d9deea;
  box-shadow: none;
  cursor: not-allowed;
}
.round-btn.stop {
  background: #fff;
  border: 1px solid #e2e5ee;
  color: #475467;
}
.round-btn.stop:hover:not(:disabled) {
  background: #f7f8fc;
}
.stop-square {
  width: 11px;
  height: 11px;
  border-radius: 2px;
  background: #475467;
}
.spin {
  animation: spin 1s linear infinite;
}
@keyframes spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}
@media (max-width: 768px) {
  .composer-wrap {
    padding: 8px 12px 8px;
  }
  .composer-hint {
    display: none;
  }
}
</style>
