<template>
  <div class="agent-sidebar" :class="{ collapsed: store.sidebarCollapsed }">
    <div class="side-head">
      <button type="button" class="new-chat-btn" :title="store.sidebarCollapsed ? '新建会话' : ''" @click="newChat">
        <el-icon><Plus /></el-icon>
        <span v-if="!store.sidebarCollapsed">新建会话</span>
      </button>
      <button type="button" class="icon-btn collapse-btn" :title="store.sidebarCollapsed ? '展开侧栏' : '收起侧栏'" @click="store.toggleSidebar()">
        <el-icon><component :is="store.sidebarCollapsed ? 'Expand' : 'Fold'" /></el-icon>
      </button>
    </div>

    <div v-if="!store.sidebarCollapsed" class="thread-scroll">
      <div v-if="store.threadsLoading && !store.threads.length" class="thread-skeleton">
        <el-skeleton :rows="6" animated />
      </div>
      <template v-else>
        <div v-if="!store.threads.length" class="thread-empty">还没有会话，问点什么开始吧</div>
        <div v-for="g in groups" :key="g.label" class="thread-group">
          <div class="group-label">{{ g.label }}</div>
          <div
            v-for="t in g.items"
            :key="t.id"
            class="thread-item"
            :class="{ active: t.id === store.activeThreadId }"
            @click="selectThread(t.id)"
          >
            <span class="thread-title">{{ t.title || '新会话' }}</span>
            <el-dropdown trigger="click" @command="(cmd: string) => onItemCommand(cmd, t)" @click.stop>
              <button type="button" class="item-more" title="更多" @click.stop>
                <el-icon><MoreFilled /></el-icon>
              </button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="rename"><el-icon><EditPen /></el-icon>重命名</el-dropdown-item>
                  <el-dropdown-item command="delete" divided><el-icon><Delete /></el-icon>删除</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>
        </div>
        <div v-if="store.threadsHasMore" class="load-more-wrap">
          <el-button size="small" text :loading="store.threadsLoading" @click="store.loadMoreThreads()">
            加载更多会话
          </el-button>
        </div>
      </template>
    </div>

    <div class="side-foot">
      <button type="button" class="foot-btn" :title="store.sidebarCollapsed ? '记忆' : ''" @click="$emit('open-memory')">
        <el-icon><Memo /></el-icon>
        <span v-if="!store.sidebarCollapsed">记忆</span>
      </button>
      <router-link to="/account/ai-points" class="foot-btn points" :title="store.sidebarCollapsed ? 'AI 点数' : ''">
        <el-icon><Star /></el-icon>
        <span v-if="!store.sidebarCollapsed">AI 点数 <span class="points-num">{{ store.balance ?? '--' }}</span></span>
      </router-link>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useAgentStore } from '@/stores/agent'
import type { ThreadSummary } from '@/types/agent'

const emit = defineEmits<{ (e: 'open-memory'): void }>()
const store = useAgentStore()
const router = useRouter()

const groups = computed(() => {
  const now = new Date()
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime()
  const weekAgo = startOfToday - 6 * 24 * 3600 * 1000
  const today: ThreadSummary[] = []
  const week: ThreadSummary[] = []
  const older: ThreadSummary[] = []
  for (const t of store.threads) {
    const ts = t.updated_at ? new Date(t.updated_at).getTime() : 0
    if (ts >= startOfToday) today.push(t)
    else if (ts >= weekAgo) week.push(t)
    else older.push(t)
  }
  const out: { label: string; items: ThreadSummary[] }[] = []
  if (today.length) out.push({ label: '今天', items: today })
  if (week.length) out.push({ label: '最近 7 天', items: week })
  if (older.length) out.push({ label: '更早', items: older })
  return out
})

function newChat() {
  store.selectThread(undefined)
  if (router.currentRoute.value.path !== '/agent') router.push('/agent')
}

function selectThread(id: string) {
  if (store.activeThreadId === id) return
  router.push(`/agent/${id}`)
}

async function onItemCommand(cmd: string, t: ThreadSummary) {
  if (cmd === 'rename') {
    try {
      const { value } = await ElMessageBox.prompt('输入新的会话名称', '重命名会话', {
        inputValue: t.title,
        inputValidator: (v: string) => (v && v.trim().length >= 1 && v.trim().length <= 50) || '名称需为 1-50 个字符',
        confirmButtonText: '保存',
        cancelButtonText: '取消',
      })
      if (value && value.trim()) await store.renameThread(t.id, value.trim())
    } catch {
      /* 取消 */
    }
  } else if (cmd === 'delete') {
    try {
      await ElMessageBox.confirm(
        `删除会话「${t.title || '新会话'}」？该会话的消息记录与产物关联将被删除，不可恢复。`,
        '删除会话',
        { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消', confirmButtonClass: 'el-button--danger' },
      )
      const ok = await store.deleteThread(t.id)
      if (ok) ElMessage.success('会话已删除')
    } catch {
      /* 取消 */
    }
  }
}
</script>

<style scoped>
.agent-sidebar {
  width: 264px;
  flex: none;
  display: flex;
  flex-direction: column;
  background: #f7f8fc;
  border-right: 1px solid #e9edf5;
  height: 100%;
  min-height: 0;
  transition: width 0.16s ease;
}
.agent-sidebar.collapsed {
  width: 56px;
}

.icon-btn {
  border: none;
  background: transparent;
  color: #8a94a6;
  cursor: pointer;
  padding: 5px;
  border-radius: 7px;
  display: inline-flex;
}
.icon-btn:hover {
  background: #e9edf8;
  color: var(--brand-600);
}
.side-head {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 12px 10px 6px 12px;
  min-height: 0;
}
.new-chat-btn {
  flex: 1;
  height: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  border: 1px solid #dfe3f5;
  background: #fff;
  border-radius: 10px;
  color: var(--brand-600);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  box-shadow: 0 1px 2px rgba(31, 36, 48, 0.04);
  transition: all 0.15s;
}
.new-chat-btn:hover {
  background: var(--brand-50);
  border-color: var(--brand-400);
  box-shadow: 0 2px 8px rgba(84, 82, 214, 0.1);
}
.collapse-btn {
  flex: none;
  width: 30px;
  height: 30px;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
}
.agent-sidebar.collapsed .side-head {
  flex-direction: column;
  gap: 8px;
  padding: 12px 8px 4px;
}
.agent-sidebar.collapsed .new-chat-btn {
  flex: none;
  width: 36px;
  height: 36px;
  padding: 0;
}
.thread-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 0 8px 10px;
}
.thread-skeleton {
  padding: 8px 6px;
}
.thread-empty {
  padding: 24px 10px;
  text-align: center;
  color: #98a2b3;
  font-size: 12.5px;
  line-height: 1.6;
}
.group-label {
  padding: 12px 10px 5px;
  font-size: 11.5px;
  font-weight: 400;
  color: #98a2b3;
}
.thread-item {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 9px 8px 9px 12px;
  margin-bottom: 2px;
  border-radius: 10px;
  border: 1px solid transparent;
  cursor: pointer;
  color: #475467;
  font-size: 13px;
  font-weight: 400;
  transition: all 0.12s;
}
.thread-item:hover {
  background: #eef1fa;
  color: #344054;
}
.thread-item.active {
  background: #e9edff;
  border-color: #dbe1fb;
  color: #3f3fd1;
  font-weight: 500;
}
.thread-title {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.item-more {
  border: none;
  background: transparent;
  color: #98a2b3;
  cursor: pointer;
  padding: 2px;
  border-radius: 5px;
  opacity: 0;
  display: inline-flex;
}
.thread-item:hover .item-more,
.thread-item.active .item-more {
  opacity: 1;
}
.item-more:hover {
  background: #dfe5fb;
  color: var(--brand-600);
}
.load-more-wrap {
  text-align: center;
  padding: 6px 0;
}
.side-foot {
  border-top: 1px solid #e9edf5;
  padding: 8px 10px 10px;
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 4px;
}
.foot-btn {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  padding: 7px 6px;
  border-radius: 8px;
  border: none;
  background: transparent;
  color: #667085;
  font-size: 12.5px;
  font-weight: 400;
  cursor: pointer;
  text-align: center;
  transition: all 0.12s;
  white-space: nowrap;
}
.foot-btn:hover {
  background: #eef1fa;
  color: var(--brand-600);
}
.points-num {
  font-weight: 500;
  color: inherit;
  font-variant-numeric: tabular-nums;
  margin-left: 1px;
}
.agent-sidebar.collapsed .side-foot {
  flex-direction: column;
  align-items: center;
}
.agent-sidebar.collapsed .foot-btn {
  flex: none;
  width: 38px;
  justify-content: center;
  padding: 8px 0;
}
</style>
