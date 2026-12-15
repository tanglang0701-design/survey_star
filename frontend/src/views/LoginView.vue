<template>
  <div class="auth-page">
    <div class="auth-deco deco-1"></div>
    <div class="auth-deco deco-2"></div>
    <div class="auth-card card">
      <div class="auth-head">
        <LogoBrand :size="26" />
        <h1>欢迎回来</h1>
        <p class="muted">登录后创建问卷、考试与展示页</p>
      </div>
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top" @submit.prevent="onSubmit">
        <el-form-item label="用户名" prop="username">
          <el-input v-model="form.username" placeholder="请输入用户名" size="large" autocomplete="username">
            <template #prefix><el-icon><User /></el-icon></template>
          </el-input>
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input
            v-model="form.password"
            type="password"
            placeholder="请输入密码"
            size="large"
            show-password
            autocomplete="current-password"
            @keyup.enter="onSubmit"
          >
            <template #prefix><el-icon><Lock /></el-icon></template>
          </el-input>
        </el-form-item>
        <el-button type="primary" size="large" class="submit-btn" :loading="loading" @click="onSubmit">
          登 录
        </el-button>
      </el-form>
      <div class="auth-foot muted">
        还没有账号？
        <router-link to="/register" class="link-strong">立即注册</router-link>
      </div>
      <div class="help-entry">
        <router-link to="/help">帮助中心</router-link>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { authApi } from '@/api'
import { useAuthStore } from '@/stores/auth'
import LogoBrand from '@/components/LogoBrand.vue'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const formRef = ref<FormInstance>()
const loading = ref(false)
const form = reactive({ username: 'tanglang', password: '111111' })
const rules: FormRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

async function onSubmit() {
  if (!formRef.value) return
  const ok = await formRef.value.validate().catch(() => false)
  if (!ok) return
  loading.value = true
  try {
    const res = await authApi.login({ username: form.username.trim(), password: form.password })
    auth.setAuth(res)
    ElMessage.success('登录成功')
    const redirect = (route.query.redirect as string) || '/surveys'
    router.replace(redirect)
  } catch (e: any) {
    ElMessage.error(e.message || '登录失败')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.auth-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px 16px;
  background: linear-gradient(135deg, #eef0ff 0%, #f7f3ff 45%, #eef7ff 100%);
  position: relative;
  overflow: hidden;
}
.auth-deco {
  position: absolute;
  border-radius: 50%;
  filter: blur(60px);
  opacity: 0.55;
  pointer-events: none;
}
.deco-1 {
  width: 380px;
  height: 380px;
  background: #c7d2fe;
  top: -120px;
  right: -80px;
}
.deco-2 {
  width: 340px;
  height: 340px;
  background: #e9d5ff;
  bottom: -120px;
  left: -80px;
}
.auth-card {
  position: relative;
  width: 100%;
  max-width: 420px;
  padding: 36px 34px 30px;
  z-index: 1;
}
.auth-head {
  text-align: center;
  margin-bottom: 24px;
}
.auth-head h1 {
  margin: 18px 0 6px;
  font-size: 24px;
}
.auth-head p {
  margin: 0;
  font-size: 14px;
}
.submit-btn {
  width: 100%;
  margin-top: 6px;
  font-weight: 600;
  letter-spacing: 2px;
  background: linear-gradient(120deg, #5452d6, #7c3aed);
  border: none;
}
.auth-foot {
  margin-top: 20px;
  text-align: center;
  font-size: 14px;
}
.link-strong {
  font-weight: 600;
}
.help-entry {
  margin-top: 12px;
  text-align: center;
  font-size: 13px;
}
.help-entry a {
  color: var(--text-sub);
}
.help-entry a:hover {
  color: var(--brand-600);
}
@media (max-width: 480px) {
  .auth-card {
    padding: 28px 20px 24px;
  }
}
</style>
