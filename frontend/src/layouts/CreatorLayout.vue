<template>
  <div class="creator-shell">
    <header class="topbar">
      <div class="topbar-inner">
        <router-link to="/surveys" class="brand-link">
          <LogoBrand :size="20" />
        </router-link>
        <nav class="nav-desktop">
          <router-link to="/agent" class="nav-item agent-tab" :class="{ active: route.path.startsWith('/agent') }">
            <img :src="agentLogo" class="nav-agent-logo" alt="AI 助手" />
            AI 助手
          </router-link>
          <router-link to="/surveys" class="nav-item" :class="{ active: route.path.startsWith('/surveys') }">
            <el-icon><Document /></el-icon>我的问卷
          </router-link>
          <router-link
            to="/account/ai-points"
            class="nav-item"
            :class="{ active: route.path.startsWith('/account/ai-points') }"
          >
            <el-icon><Star /></el-icon>AI 点数
          </router-link>
          <router-link
            to="/account/tokens"
            class="nav-item"
            :class="{ active: route.path.startsWith('/account/tokens') }"
          >
            <el-icon><Key /></el-icon>API Token
          </router-link>
          <router-link to="/help" class="nav-item">
            <el-icon><QuestionFilled /></el-icon>帮助
          </router-link>
        </nav>
        <div class="topbar-right">
          <el-dropdown trigger="click" @command="onCommand">
            <span class="user-chip">
              <span class="avatar">{{ initial }}</span>
              <span class="uname">{{ auth.user?.nickname || auth.user?.username || '用户' }}</span>
              <el-icon><ArrowDown /></el-icon>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="account">个人中心</el-dropdown-item>
                <el-dropdown-item command="points">AI 点数</el-dropdown-item>
                <el-dropdown-item command="tokens">API Token</el-dropdown-item>
                <el-dropdown-item divided command="logout">退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
          <button class="menu-btn" aria-label="菜单" @click="drawer = true">
            <el-icon :size="22"><Menu /></el-icon>
          </button>
        </div>
      </div>
    </header>

    <main class="creator-main">
      <router-view />
    </main>

    <el-drawer v-model="drawer" direction="rtl" size="250px" title="">
      <template #header>
        <LogoBrand :size="18" />
      </template>
      <div class="drawer-nav">
        <router-link to="/agent" class="drawer-item agent-drawer-item" @click="drawer = false">
          <img :src="agentLogo" class="nav-agent-logo" alt="AI 助手" />
          AI 助手
        </router-link>
        <router-link to="/surveys" class="drawer-item" @click="drawer = false">
          <el-icon><Document /></el-icon>我的问卷
        </router-link>
        <router-link to="/account/ai-points" class="drawer-item" @click="drawer = false">
          <el-icon><Star /></el-icon>AI 点数
        </router-link>
        <router-link to="/account" class="drawer-item" @click="drawer = false">
          <el-icon><User /></el-icon>个人中心
        </router-link>
        <router-link to="/account/tokens" class="drawer-item" @click="drawer = false">
          <el-icon><Key /></el-icon>API Token
        </router-link>
        <router-link to="/help" class="drawer-item" @click="drawer = false">
          <el-icon><QuestionFilled /></el-icon>帮助中心
        </router-link>
        <a class="drawer-item danger" @click="onCommand('logout')">
          <el-icon><SwitchButton /></el-icon>退出登录
        </a>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import LogoBrand from '@/components/LogoBrand.vue'
import agentLogo from '@/assets/agent-mascot.svg'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const drawer = ref(false)

const initial = computed(() => {
  const name = auth.user?.nickname || auth.user?.username || 'U'
  return name.slice(0, 1).toUpperCase()
})

onMounted(async () => {
  if (!auth.user && auth.token) {
    await auth.fetchMe()
  }
})

function onCommand(cmd: string) {
  drawer.value = false
  if (cmd === 'account') router.push('/account')
  else if (cmd === 'points') router.push('/account/ai-points')
  else if (cmd === 'tokens') router.push('/account/tokens')
  else if (cmd === 'logout') {
    auth.logout()
    router.push('/login')
  }
}
</script>

<style scoped>
.creator-shell {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}
.topbar {
  position: sticky;
  top: 0;
  z-index: 100;
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--border-color);
}
.topbar-inner {
  max-width: 1240px;
  margin: 0 auto;
  height: 62px;
  padding: 0 24px;
  display: flex;
  align-items: center;
  gap: 36px;
}
.brand-link {
  display: flex;
  align-items: center;
}
.nav-desktop {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
}
.nav-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 10px;
  color: var(--text-sub);
  font-size: 15px;
  font-weight: 500;
  transition: all 0.15s;
}
.nav-agent-logo {
  width: 24px;
  height: 24px;
  display: block;
  flex: none;
}
.nav-item.agent-tab {
  font-size: 16px;
  font-weight: 500;
  color: #4338ca;
  gap: 8px;
  padding: 8px 16px 8px 12px;
  background: linear-gradient(135deg, #eef2ff 0%, #f5f3ff 100%);
  border: 1px solid #e0e7ff;
}
.nav-item.agent-tab:hover {
  color: #3730a3;
  background: linear-gradient(135deg, #e4eaff 0%, #efeaff 100%);
  border-color: #c7d2fe;
}
.nav-item.agent-tab.active {
  color: #3730a3;
  background: linear-gradient(135deg, #e0e7ff 0%, #ede9fe 100%);
  border-color: #c7d2fe;
  box-shadow: 0 2px 10px rgba(79, 70, 229, 0.14);
}
.drawer-item.agent-drawer-item {
  font-weight: 500;
  color: #4338ca;
  background: #f5f7ff;
}
.nav-item:hover {
  color: var(--brand-600);
  background: var(--brand-50);
}
.nav-item.active {
  color: var(--brand-600);
  background: var(--brand-100);
}
.topbar-right {
  display: flex;
  align-items: center;
  gap: 10px;
}
.user-chip {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 5px 10px 5px 6px;
  border-radius: 999px;
  cursor: pointer;
  color: var(--text-main);
  font-size: 14px;
  line-height: 1.4;
  outline: none;
  transition: background 0.15s;
}
.user-chip:hover {
  background: #f1f3f9;
}
.avatar {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-weight: 700;
  font-size: 13px;
  background: linear-gradient(135deg, #6366f1, #a855f7);
}
.uname {
  max-width: 120px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  line-height: 1.5;
  padding: 1px 0;
}
.menu-btn {
  display: none;
  border: none;
  background: transparent;
  color: var(--text-main);
  padding: 6px;
  cursor: pointer;
  border-radius: 8px;
}
.menu-btn:hover {
  background: #f1f3f9;
}
.creator-main {
  flex: 1;
}
.drawer-nav {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.drawer-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 14px;
  border-radius: 10px;
  color: var(--text-main);
  font-size: 15px;
  cursor: pointer;
}
.drawer-item:hover {
  background: var(--brand-50);
  color: var(--brand-600);
}
.drawer-item.danger {
  color: #e5484d;
}
@media (max-width: 768px) {
  .topbar-inner {
    padding: 0 14px;
    gap: 12px;
    height: 56px;
  }
  .nav-desktop {
    display: none;
  }
  .topbar-right {
    margin-left: auto;
  }
  .menu-btn {
    display: inline-flex;
    align-items: center;
  }
  .uname {
    display: none;
  }
}
</style>
