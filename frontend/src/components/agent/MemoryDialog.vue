<template>
  <el-dialog
    :model-value="modelValue"
    title="AI 助手记住的信息"
    width="540px"
    append-to-body
    @update:model-value="(v: boolean) => $emit('update:modelValue', v)"
    @open="onOpen"
  >
    <div v-if="!store.memory.enabled" class="mem-empty">长期记忆当前未启用。</div>
    <div v-else-if="store.memory.loading" class="mem-loading">
      <el-skeleton :rows="4" animated />
    </div>
    <div v-else-if="!store.memory.items.length" class="mem-empty">还没有记住任何信息。</div>
    <div v-else class="mem-list">
      <div v-for="item in store.memory.items" :key="item.key" class="mem-item">
        <div class="mem-item-head">
          <span class="mem-key">{{ labelOf(item.key) }}</span>
          <span v-if="item.updated_at" class="mem-time">{{ fmtTime(item.updated_at) }}</span>
          <button type="button" class="mem-del" title="删除这条记忆" @click="removeItem(item.key)">
            <el-icon><Delete /></el-icon>
          </button>
        </div>
        <div class="mem-text">{{ item.text }}</div>
      </div>
    </div>
    <template #footer>
      <div class="mem-footer">
        <span class="mem-tip">AI 助手会在你明确要求记住，或发现你的长期偏好时保存信息；你可以随时删除。</span>
        <div class="mem-footer-btns">
          <el-button :disabled="!store.memory.items.length" :loading="clearing" @click="clearAll">清空全部</el-button>
          <el-button type="primary" @click="$emit('update:modelValue', false)">关闭</el-button>
        </div>
      </div>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useAgentStore } from '@/stores/agent'

const props = defineProps<{ modelValue: boolean }>()
defineEmits<{ (e: 'update:modelValue', v: boolean): void }>()
const store = useAgentStore()
const clearing = ref(false)

const LABELS: Record<string, string> = {
  profile: '用户信息',
  survey_preferences: '问卷偏好',
  exam_preferences: '考试偏好',
  webpage_preferences: '网页偏好',
  notes: '其他备注',
}

function labelOf(key: string) {
  return LABELS[key] || key
}

function fmtTime(s?: string | null) {
  if (!s) return ''
  try {
    const d = new Date(s)
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(
      d.getHours(),
    ).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
  } catch {
    return s
  }
}

function onOpen() {
  store.loadMemory()
}

async function removeItem(key: string) {
  try {
    await ElMessageBox.confirm(`删除「${labelOf(key)}」这条记忆？`, '删除记忆', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    })
    await store.deleteMemoryItem(key)
    ElMessage.success('已删除')
  } catch {
    /* 取消 */
  }
}

async function clearAll() {
  try {
    await ElMessageBox.confirm('清空全部长期记忆？清空后 AI 助手将不再记得你的偏好。', '清空记忆', {
      type: 'warning',
      confirmButtonText: '清空',
      cancelButtonText: '取消',
    })
    clearing.value = true
    await store.clearMemory()
    ElMessage.success('已清空')
  } catch {
    /* 取消 */
  } finally {
    clearing.value = false
  }
}
</script>

<style scoped>
.mem-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 50vh;
  overflow-y: auto;
}
.mem-item {
  border: 1px solid var(--border-color);
  border-radius: 10px;
  padding: 10px 12px;
  background: #fafbff;
}
.mem-item-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 5px;
}
.mem-key {
  font-weight: 600;
  font-size: 13.5px;
  color: var(--text-main);
}
.mem-time {
  font-size: 11.5px;
  color: #98a2b3;
}
.mem-del {
  margin-left: auto;
  border: none;
  background: transparent;
  color: #98a2b3;
  cursor: pointer;
  padding: 3px;
  border-radius: 6px;
}
.mem-del:hover {
  color: #dc2626;
  background: #fef2f2;
}
.mem-text {
  font-size: 13px;
  color: #475467;
  line-height: 1.65;
  white-space: pre-wrap;
  word-break: break-word;
}
.mem-empty {
  padding: 26px 10px;
  text-align: center;
  color: #98a2b3;
  font-size: 13px;
}
.mem-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.mem-tip {
  font-size: 12px;
  color: #98a2b3;
  text-align: left;
  flex: 1;
  min-width: 200px;
}
.mem-footer-btns {
  display: flex;
  gap: 8px;
}
</style>
