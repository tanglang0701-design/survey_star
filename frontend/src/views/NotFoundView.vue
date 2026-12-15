<template>
  <div class="nf-page">
    <div class="card nf-card">
      <LogoBrand :size="22" />
      <div class="nf-code">404</div>
      <h1>页面不存在</h1>
      <p class="muted">你访问的页面可能已被移除，或链接地址有误。</p>
      <el-button type="primary" @click="router.replace('/surveys')">返回首页</el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import LogoBrand from '@/components/LogoBrand.vue'

const router = useRouter()
</script>

<style scoped>
.nf-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px 16px;
  background: linear-gradient(135deg, #eef0ff 0%, #f7f3ff 45%, #eef7ff 100%);
}
.nf-card {
  max-width: 420px;
  width: 100%;
  padding: 40px 28px;
  text-align: center;
}
.nf-code {
  font-size: 64px;
  font-weight: 800;
  line-height: 1.1;
  margin: 18px 0 6px;
  background: linear-gradient(120deg, #4f46e5, #a855f7);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}
.nf-card h1 {
  margin: 0 0 8px;
  font-size: 20px;
}
.nf-card p {
  margin: 0 0 20px;
  font-size: 14px;
}
</style>
