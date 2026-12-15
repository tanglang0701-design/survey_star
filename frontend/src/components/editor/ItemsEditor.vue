<template>
  <div class="items-editor">
    <div
      v-for="(item, idx) in items"
      :key="item.id"
      class="item-row"
      :class="{ 'is-hidden': item.is_hidden }"
    >
      <span class="item-dot">{{ idx + 1 }}</span>
      <el-input v-model="item.label" size="small" :placeholder="`${labelPrefix}${idx + 1}`" />
      <slot name="extra" :item="item" :index="idx" />
      <el-tooltip v-if="allowHide" :content="item.is_hidden ? '恢复显示' : '隐藏（不向填写者展示）'" placement="top">
        <el-button size="small" text class="icon-btn" @click="toggleHidden(item)">
          <el-icon><component :is="item.is_hidden ? 'Hide' : 'View'" /></el-icon>
        </el-button>
      </el-tooltip>
      <el-tooltip v-if="isLocked(item.id)" content="已被作答，只能隐藏不能删除" placement="top">
        <span class="lock-ic"><el-icon><Lock /></el-icon></span>
      </el-tooltip>
      <el-button
        v-else
        size="small"
        text
        class="icon-btn danger"
        :disabled="items.length <= minItems"
        @click="remove(idx)"
      >
        <el-icon><Delete /></el-icon>
      </el-button>
    </div>
    <el-button size="small" plain class="add-btn" @click="add">
      <el-icon><Plus /></el-icon>{{ addLabel || `添加${labelPrefix}` }}
    </el-button>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { QItem } from '@/types'
import { newId } from '@/utils/questionDefaults'

const props = withDefaults(
  defineProps<{
    labelPrefix?: string
    addLabel?: string
    idPrefix?: string
    lockedIds?: string[]
    allowHide?: boolean
    minItems?: number
  }>(),
  {
    labelPrefix: '选项',
    addLabel: '',
    idPrefix: 'o',
    lockedIds: () => [],
    allowHide: true,
    minItems: 0,
  },
)

const items = defineModel<QItem[]>('modelValue', { required: true })
const lockedSet = computed(() => new Set(props.lockedIds || []))

function isLocked(id: string) {
  return lockedSet.value.has(id)
}

function add() {
  items.value.push({
    id: newId(props.idPrefix),
    label: `${props.labelPrefix}${items.value.length + 1}`,
    is_hidden: false,
  })
}

function remove(idx: number) {
  if (items.value.length <= props.minItems) return
  items.value.splice(idx, 1)
}

function toggleHidden(item: QItem) {
  item.is_hidden = !item.is_hidden
}
</script>

<style scoped>
.items-editor {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.item-row {
  display: flex;
  align-items: center;
  gap: 6px;
}
.item-row.is-hidden {
  opacity: 0.55;
}
.item-dot {
  flex: none;
  width: 20px;
  height: 20px;
  border-radius: 6px;
  background: #eef0ff;
  color: #5b5bd6;
  font-size: 11px;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.item-row :deep(.el-input) {
  flex: 1;
  min-width: 0;
}
.icon-btn {
  padding: 4px;
  margin: 0;
  color: #8b93a7;
}
.icon-btn:hover {
  color: var(--brand-600);
}
.icon-btn.danger:hover {
  color: #e5484d;
}
.lock-ic {
  color: #b0b7c9;
  display: inline-flex;
  padding: 4px;
}
.add-btn {
  align-self: flex-start;
  border-style: dashed;
}
</style>
