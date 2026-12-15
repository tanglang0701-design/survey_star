<template>
  <div class="agent-page">
    <div class="sidebar-wrap" :class="{ 'mobile-open': mobileSidebarOpen }">
      <AgentSidebar @open-memory="memoryDialogOpen = true" />
    </div>
    <div v-if="mobileSidebarOpen" class="mobile-backdrop" @click="mobileSidebarOpen = false" />

    <AgentChat class="agent-chat-main" @toggle-sidebar="mobileSidebarOpen = !mobileSidebarOpen" />

    <ArtifactPanel v-if="store.preview.open && store.preview.tabs.length" />

    <MemoryDialog v-model="memoryDialogOpen" />
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAgentStore } from '@/stores/agent'
import AgentSidebar from '@/components/agent/AgentSidebar.vue'
import AgentChat from '@/components/agent/AgentChat.vue'
import ArtifactPanel from '@/components/agent/ArtifactPanel.vue'
import MemoryDialog from '@/components/agent/MemoryDialog.vue'

const route = useRoute()
const store = useAgentStore()
const memoryDialogOpen = ref(false)
const mobileSidebarOpen = ref(false)

watch(
  () => route.params.threadId,
  (val) => {
    const id = typeof val === 'string' && val ? val : undefined
    mobileSidebarOpen.value = false
    if (id && id === store.activeThreadId) return
    if (!id && !store.activeThreadId) {
      // 已在空态
      if (!store.messages.length) store.selectThread(undefined)
      return
    }
    if (!id && store.activeThreadId) {
      // 用户从已有会话切到新建会话路径
      store.selectThread(undefined)
      return
    }
    store.selectThread(id)
  },
  { immediate: true },
)

onMounted(() => {
  store.loadThreads(true)
  store.loadBalance()
})
</script>

<style scoped>
.agent-page {
  display: flex;
  height: calc(100vh - 63px);
  min-height: 420px;
  overflow: hidden;
  background: #fff;
  position: relative;
}
:global(body:has(.agent-page)),
:global(html:has(.agent-page)),
:global(.creator-main:has(.agent-page)) {
  overflow: hidden;
}
.sidebar-wrap {
  height: 100%;
  flex: none;
  display: flex;
}
.agent-chat-main {
  height: 100%;
}
.mobile-backdrop {
  display: none;
}
@media (max-width: 768px) {
  .agent-page {
    height: calc(100vh - 57px);
  }
  .sidebar-wrap {
    position: absolute;
    top: 0;
    left: 0;
    bottom: 0;
    z-index: 45;
    transform: translateX(-105%);
    transition: transform 0.2s;
    box-shadow: 8px 0 24px rgba(31, 36, 48, 0.14);
  }
  .sidebar-wrap.mobile-open {
    transform: translateX(0);
  }
  .mobile-backdrop {
    display: block;
    position: absolute;
    inset: 0;
    z-index: 40;
    background: rgba(15, 23, 42, 0.3);
  }
}
</style>
