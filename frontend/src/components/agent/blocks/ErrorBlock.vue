<template>
  <div class="error-block">
    <el-icon><WarningFilled /></el-icon>
    <span>{{ block.message || '生成失败，请稍后重试' }}</span>
  </div>
</template>

<script setup lang="ts">
defineProps<{ block: { code?: string; message: string } }>()
</script>

<style scoped>
.error-block {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin: 8px 0;
  padding: 8px 10px;
  border-radius: 9px;
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #b91c1c;
  font-size: 13px;
  line-height: 1.6;
}
</style>
