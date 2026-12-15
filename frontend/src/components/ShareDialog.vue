<template>
  <el-dialog :model-value="modelValue" title="分享问卷" width="480px" align-center @update:model-value="close">
    <div class="share-body">
      <div v-if="url" class="qr-box">
        <img v-if="qrDataUrl" :src="qrDataUrl" alt="分享二维码" class="qr-img" />
        <div class="qr-name"><LogoBrand :size="14" /> <span class="muted">{{ title }}</span></div>
      </div>
      <div class="share-link-row">
        <el-input :model-value="url" readonly size="large" />
        <el-button size="large" @click="onVisit">
          <el-icon><TopRight /></el-icon>访问
        </el-button>
        <el-button type="primary" size="large" @click="onCopy">
          <el-icon><CopyDocument /></el-icon>复制
        </el-button>
      </div>
      <p class="muted tip">任何人打开该链接即可匿名访问，无需登录。</p>
    </div>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import QRCode from 'qrcode'
import LogoBrand from '@/components/LogoBrand.vue'
import { copyText } from '@/utils/helpers'

const props = defineProps<{
  modelValue: boolean
  url: string
  title?: string
}>()

const emit = defineEmits<{ (e: 'update:modelValue', v: boolean): void }>()

const qrDataUrl = ref('')

watch(
  () => [props.modelValue, props.url],
  async () => {
    if (!props.modelValue || !props.url) return
    try {
      qrDataUrl.value = await QRCode.toDataURL(props.url, {
        width: 240,
        margin: 1,
        color: { dark: '#1f2430', light: '#ffffff' },
      })
    } catch {
      qrDataUrl.value = ''
    }
  },
  { immediate: true },
)

function close(v: boolean) {
  emit('update:modelValue', v)
}

function onVisit() {
  if (!props.url) return
  window.open(props.url, '_blank', 'noopener')
}

async function onCopy() {
  try {
    await copyText(props.url)
    ElMessage.success('链接已复制')
  } catch {
    ElMessage.error('复制失败，请手动选择复制')
  }
}
</script>

<style scoped>
.share-body {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
}
.qr-box {
  padding: 14px 14px 10px;
  border-radius: 16px;
  background: #f8f9ff;
  border: 1px solid var(--border-color);
  text-align: center;
}
.qr-img {
  width: 200px;
  height: 200px;
  display: block;
  border-radius: 8px;
}
.qr-name {
  margin-top: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  font-size: 12px;
  max-width: 220px;
}
.qr-name .muted {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
}
.share-link-row {
  display: flex;
  gap: 8px;
  width: 100%;
}
.share-link-row :deep(.el-button + .el-button) {
  margin-left: 0;
}
.share-link-row .el-input {
  flex: 1;
}
.tip {
  margin: 0;
  font-size: 12px;
  text-align: center;
}
</style>
