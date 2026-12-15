<template>
  <div class="artifact-card">
    <div class="artifact-icon" :class="artifact.type">
      <el-icon v-if="artifact.type === 'webpage'"><Monitor /></el-icon>
      <el-icon v-else-if="artifact.type === 'exam'"><EditPen /></el-icon>
      <el-icon v-else><Document /></el-icon>
    </div>
    <div class="artifact-info">
      <div class="artifact-title">{{ artifact.title }}</div>
      <div class="artifact-meta">{{ metaText }}</div>
    </div>
    <div class="artifact-actions">
      <el-button size="small" type="primary" plain @click="$emit('preview')">预览</el-button>
      <el-button v-if="artifact.public_url" size="small" @click="openLink">访问</el-button>
      <el-button size="small" @click="edit">编辑 ↗</el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { Artifact } from '@/types/agent'

const props = defineProps<{ artifact: Artifact }>()
defineEmits<{ (e: 'preview'): void }>()

const TYPE_LABELS: Record<string, string> = { normal: '普通问卷', exam: '考试', webpage: '网页' }
const STATUS_LABELS: Record<string, string> = { draft: '草稿', published: '已发布', closed: '已关闭' }

const metaText = computed(() => {
  const parts = [TYPE_LABELS[props.artifact.type] || props.artifact.type]
  parts.push(STATUS_LABELS[props.artifact.status] || props.artifact.status)
  if (props.artifact.question_count != null && props.artifact.type !== 'webpage') {
    parts.push(`${props.artifact.question_count} 题`)
  }
  return parts.join(' · ')
})

function openLink() {
  const url = props.artifact.public_url || ''
  if (!url) return
  const full = url.startsWith('http') ? url : `${location.origin}${url}`
  window.open(full, '_blank', 'noopener')
}

function edit() {
  window.open(`/surveys/${props.artifact.survey_id}/design`, '_blank', 'noopener')
}
</script>

<style scoped>
.artifact-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 13px 16px;
  margin: 12px 0 4px;
  background: #fff;
  border: 1px solid #e4e8f2;
  border-radius: 14px;
  box-shadow: 0 2px 10px rgba(31, 36, 48, 0.04);
  transition: border-color 0.15s, box-shadow 0.15s;
}
.artifact-card:hover {
  border-color: #c7d2fe;
  box-shadow: 0 4px 16px rgba(84, 82, 214, 0.08);
}
.artifact-icon {
  width: 40px;
  height: 40px;
  border-radius: 11px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  flex: none;
  background: #eef2ff;
  color: #4f46e5;
}
.artifact-icon.webpage {
  background: #f3e8ff;
  color: #7c3aed;
}
.artifact-icon.exam {
  background: #fff4e5;
  color: #d97706;
}
.artifact-info {
  flex: 1;
  min-width: 0;
}
.artifact-title {
  font-size: 14px;
  font-weight: 500;
  color: #1d2433;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.artifact-meta {
  margin-top: 3px;
  font-size: 11.5px;
  color: #7a8599;
}
.artifact-actions {
  display: flex;
  gap: 6px;
  flex: none;
  flex-wrap: wrap;
  justify-content: flex-end;
}
.artifact-actions :deep(.el-button + .el-button) {
  margin-left: 0;
}
.artifact-actions :deep(.el-button) {
  border-radius: 8px;
}
</style>
