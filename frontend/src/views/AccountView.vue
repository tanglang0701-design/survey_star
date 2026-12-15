<template>
  <div class="page-container account-page">
    <h1 class="page-title">个人中心</h1>
    <p class="muted page-sub">管理你的账号信息、登录密码与 API Token</p>

    <div class="account-grid">
      <div class="card profile-card">
        <div class="profile-head">
          <div class="big-avatar">{{ initial }}</div>
          <div class="profile-name">
            <div class="nickname">{{ auth.user?.nickname || auth.user?.username || '-' }}</div>
            <div class="muted username">@{{ auth.user?.username || '-' }}</div>
          </div>
        </div>
        <div class="profile-rows">
          <div class="p-row">
            <span class="muted">用户名</span>
            <span>{{ auth.user?.username || '-' }}</span>
          </div>
          <div class="p-row">
            <span class="muted">昵称</span>
            <span>{{ auth.user?.nickname || '-' }}</span>
          </div>
          <div class="p-row">
            <span class="muted">注册时间</span>
            <span>{{ fmtDate(auth.user?.created_at) }}</span>
          </div>
          <div class="p-row">
            <span class="muted">账号状态</span>
            <el-tag type="success" size="small">正常</el-tag>
          </div>
        </div>
        <div class="profile-links">
          <el-button plain @click="router.push('/account/ai-points')">
            <el-icon><Star /></el-icon>查看 AI 点数
          </el-button>
          <el-button plain @click="router.push('/account/tokens')">
            <el-icon><Key /></el-icon>API Token
          </el-button>
          <el-button plain @click="router.push('/surveys')">
            <el-icon><Document /></el-icon>我的问卷
          </el-button>
        </div>
      </div>

      <div class="card pwd-card">
        <h2 class="card-title">修改密码</h2>
        <el-form ref="formRef" :model="form" :rules="rules" label-position="top" @submit.prevent="onSubmit">
          <el-form-item label="原密码" prop="old_password">
            <el-input v-model="form.old_password" type="password" show-password placeholder="请输入当前密码" autocomplete="current-password" />
          </el-form-item>
          <el-form-item label="新密码" prop="new_password">
            <el-input v-model="form.new_password" type="password" show-password placeholder="6–64 位新密码" autocomplete="new-password" />
          </el-form-item>
          <el-form-item label="确认新密码" prop="confirm">
            <el-input v-model="form.confirm" type="password" show-password placeholder="请再次输入新密码" autocomplete="new-password" @keyup.enter="onSubmit" />
          </el-form-item>
          <el-button type="primary" :loading="submitting" @click="onSubmit">保存新密码</el-button>
        </el-form>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { authApi } from '@/api'
import { useAuthStore } from '@/stores/auth'
import { fmtDate } from '@/utils/helpers'

const router = useRouter()
const auth = useAuthStore()
const formRef = ref<FormInstance>()
const submitting = ref(false)
const form = reactive({ old_password: '', new_password: '', confirm: '' })

const initial = computed(() => (auth.user?.nickname || auth.user?.username || 'U').slice(0, 1).toUpperCase())

const rules: FormRules = {
  old_password: [{ required: true, message: '请输入原密码', trigger: 'blur' }],
  new_password: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 6, max: 64, message: '新密码长度需为 6–64 位', trigger: 'blur' },
  ],
  confirm: [
    { required: true, message: '请再次输入新密码', trigger: 'blur' },
    {
      validator: (_r, v, cb) => {
        if (v !== form.new_password) cb(new Error('两次输入的新密码不一致'))
        else cb()
      },
      trigger: 'blur',
    },
  ],
}

onMounted(async () => {
  if (!auth.user) await auth.fetchMe()
})

async function onSubmit() {
  if (!formRef.value) return
  const ok = await formRef.value.validate().catch(() => false)
  if (!ok) return
  submitting.value = true
  try {
    await authApi.changePassword({ old_password: form.old_password, new_password: form.new_password })
    ElMessage.success('密码修改成功')
    form.old_password = ''
    form.new_password = ''
    form.confirm = ''
    formRef.value.resetFields()
  } catch (e: any) {
    ElMessage.error(e.message || '修改失败')
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.account-page {
  padding-top: 28px;
}
.page-title {
  margin: 0 0 6px;
  font-size: 26px;
}
.page-sub {
  margin: 0 0 18px;
  font-size: 14px;
}
.account-grid {
  display: grid;
  grid-template-columns: 360px minmax(0, 480px);
  gap: 16px;
  align-items: start;
}
.profile-card {
  padding: 24px 22px;
}
.profile-head {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 20px;
}
.big-avatar {
  width: 62px;
  height: 62px;
  border-radius: 50%;
  background: linear-gradient(135deg, #6366f1, #a855f7);
  color: #fff;
  font-size: 26px;
  font-weight: 800;
  display: flex;
  align-items: center;
  justify-content: center;
  flex: none;
}
.nickname {
  font-size: 19px;
  font-weight: 700;
  margin-bottom: 3px;
  word-break: break-word;
}
.username {
  font-size: 13px;
}
.profile-rows {
  border-top: 1px solid #f0f1f6;
  padding-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-bottom: 18px;
}
.p-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 14px;
  gap: 10px;
}
.profile-links {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.pwd-card {
  padding: 24px 22px;
}
.card-title {
  margin: 0 0 16px;
  font-size: 17px;
}
@media (max-width: 900px) {
  .account-grid {
    grid-template-columns: 1fr;
  }
  .page-title {
    font-size: 22px;
  }
}
</style>
