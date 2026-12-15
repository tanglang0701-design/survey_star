<template>
  <aside class="artifact-panel" :class="{ expanded }">
    <div class="panel-tabs">
      <div class="tabs-scroll">
        <div
          v-for="tab in store.preview.tabs"
          :key="tab.key"
          class="panel-tab"
          :class="{ active: tab.key === store.preview.activeKey }"
          @click="store.preview.activeKey = tab.key"
        >
          <el-icon class="tab-icon">
            <component :is="tab.kind === 'help' ? 'Reading' : tab.kind === 'webpage' ? 'Monitor' : 'Document'" />
          </el-icon>
          <span class="tab-title">{{ tab.title }}</span>
          <button type="button" class="tab-close" title="关闭标签" @click.stop="store.closePreviewTab(tab.key)">
            <el-icon><Close /></el-icon>
          </button>
        </div>
      </div>
      <div class="panel-top-actions">
        <button type="button" class="icon-btn" :title="expanded ? '还原' : '展开'" @click="expanded = !expanded">
          <el-icon><component :is="expanded ? 'Minus' : 'FullScreen'" /></el-icon>
        </button>
        <button type="button" class="icon-btn" title="关闭面板" @click="closePanel">
          <el-icon><Close /></el-icon>
        </button>
      </div>
    </div>

    <template v-if="active">
      <div class="panel-toolbar">
        <div class="tb-left">
          <span class="tb-title">{{ currentTitle }}</span>
          <span v-if="currentStatusLabel" class="status-tag" :class="currentStatus">{{ currentStatusLabel }}</span>
        </div>
        <div class="tb-right">
          <button
            v-if="currentPublicUrl"
            type="button"
            class="tb-btn"
            title="在新窗口打开访问链接"
            @click="openLink"
          >
            <el-icon><Link /></el-icon><span>访问链接</span>
          </button>
          <button v-if="active.surveyId" type="button" class="tb-btn" title="在新标签打开设计页" @click="openInNew">
            <el-icon><TopRight /></el-icon><span>编辑 ↗</span>
          </button>
          <template v-if="active.kind !== 'help'">
            <div class="device-toggle">
              <button
                type="button"
                class="tb-icon"
                :class="{ active: store.preview.device === 'desktop' }"
                title="桌面视图"
                @click="store.setPreviewDevice('desktop')"
              >
                <el-icon><Monitor /></el-icon>
              </button>
              <button
                type="button"
                class="tb-icon"
                :class="{ active: store.preview.device === 'mobile' }"
                title="移动视图"
                @click="store.setPreviewDevice('mobile')"
              >
                <el-icon><Cellphone /></el-icon>
              </button>
            </div>
          </template>
        </div>
      </div>
      <div
        class="panel-body"
        :class="{
          'device-mobile': store.preview.device === 'mobile' && active.kind !== 'help',
          'is-webpage': active.kind === 'webpage',
        }"
      >
        <div class="panel-body-inner">
          <SurveyPreview
            v-if="active.kind === 'survey' || active.kind === 'exam'"
            :key="`${active.key}-${artifactVersion}`"
            :survey-id="active.surveyId as number"
          />
          <WebpagePreview
            v-else-if="active.kind === 'webpage'"
            :key="`${active.key}-${artifactVersion}`"
            :survey-id="active.surveyId as number"
          />
          <HelpDocPreview v-else-if="active.kind === 'help'" :slug="active.slug || ''" />
        </div>
      </div>
    </template>
    <div v-else class="panel-empty">暂无打开的预览</div>
  </aside>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useAgentStore } from '@/stores/agent'
import SurveyPreview from './preview/SurveyPreview.vue'
import WebpagePreview from './preview/WebpagePreview.vue'
import HelpDocPreview from './preview/HelpDocPreview.vue'

const store = useAgentStore()
const expanded = ref(false)

const active = computed(() => store.activePreviewTab)
const currentArtifact = computed(() => {
  const tab = active.value
  if (!tab?.surveyId) return null
  return store.artifacts.find((a) => a.survey_id === tab.surveyId) || null
})
const artifactVersion = computed(() => currentArtifact.value?.updated_at || '')
const currentTitle = computed(() => {
  if (active.value?.kind === 'help') return active.value.title
  return currentArtifact.value?.title || active.value?.title || ''
})
const STATUS_LABELS: Record<string, string> = { draft: '草稿', published: '已发布', closed: '已关闭' }
const currentStatus = computed(() => currentArtifact.value?.status || '')
const currentStatusLabel = computed(() => STATUS_LABELS[currentStatus.value] || '')
const currentPublicUrl = computed(() => {
  const url = currentArtifact.value?.public_url || ''
  if (!url) return ''
  return url.startsWith('http') ? url : `${location.origin}${url}`
})

function closePanel() {
  expanded.value = false
  if (active.value && !store.preview.tabs.length) store.closePreview()
  else store.closePreview()
}

function openInNew() {
  if (!active.value?.surveyId) return
  window.open(`/surveys/${active.value.surveyId}/design`, '_blank', 'noopener')
}

function openLink() {
  if (!currentPublicUrl.value) return
  window.open(currentPublicUrl.value, '_blank', 'noopener')
}
</script>

<style scoped>
.artifact-panel {
  width: 42%;
  min-width: 380px;
  max-width: 720px;
  flex: none;
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  background: #f5f6fa;
  border-left: 1px solid var(--border-color);
}
.artifact-panel.expanded {
  position: absolute;
  inset: 0 0 0 0;
  width: auto;
  max-width: none;
  z-index: 30;
}
.panel-tabs {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 10px 0 14px;
  background: #fff;
  border-bottom: 1px solid var(--border-color);
  height: 52px;
  flex: none;
}
.tabs-scroll {
  display: flex;
  align-items: center;
  gap: 6px;
  flex: 1;
  min-width: 0;
  overflow-x: auto;
  scrollbar-width: none;
}
.tabs-scroll::-webkit-scrollbar {
  display: none;
}
.panel-tab {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 32px;
  padding: 0 8px 0 11px;
  border-radius: 9px;
  cursor: pointer;
  color: #667085;
  font-size: 12px;
  max-width: 200px;
  border: 1px solid transparent;
  white-space: nowrap;
  flex: none;
  transition: all 0.12s;
}
.panel-tab:hover {
  background: #f4f6fc;
}
.panel-tab.active {
  background: #eef2ff;
  color: #4338ca;
  border-color: #dbe2fb;
  font-weight: 500;
}
.tab-icon {
  font-size: 13px;
}
.tab-title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.tab-close {
  border: none;
  background: transparent;
  color: #98a2b3;
  cursor: pointer;
  padding: 1px;
  border-radius: 4px;
  display: inline-flex;
}
.tab-close:hover {
  background: #e0e7ff;
  color: #4338ca;
}
.panel-top-actions {
  display: flex;
  align-items: center;
  gap: 2px;
  flex: none;
}
.icon-btn {
  border: none;
  background: transparent;
  color: #8a94a6;
  cursor: pointer;
  padding: 6px;
  border-radius: 7px;
  display: inline-flex;
}
.icon-btn:hover {
  background: #eef1fa;
  color: var(--brand-600);
}
.panel-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 14px;
  background: #fff;
  border-bottom: 1px solid #eef0f6;
  min-height: 46px;
  flex: none;
  flex-wrap: wrap;
}
.tb-left {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.tb-title {
  font-size: 12.5px;
  font-weight: 500;
  color: #1d2433;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 220px;
}
.status-tag {
  font-size: 10.5px;
  padding: 1px 8px;
  border-radius: 999px;
  background: #eef2ff;
  color: #4f46e5;
  white-space: nowrap;
}
.status-tag.published {
  background: #e8f8ee;
  color: #15803d;
}
.status-tag.closed {
  background: #f3f4f6;
  color: #6b7280;
}
.tb-right {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.tb-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 28px;
  border: 1px solid #e3e7f1;
  background: #fff;
  color: #5b6478;
  font-size: 11.5px;
  padding: 0 9px;
  border-radius: 7px;
  cursor: pointer;
  transition: all 0.12s;
}
.tb-btn:hover {
  border-color: #a5b4fc;
  color: var(--brand-600);
  background: #f7f8ff;
}
.device-toggle {
  display: inline-flex;
  border: 1px solid #e3e7f1;
  border-radius: 7px;
  overflow: hidden;
  height: 28px;
}
.tb-icon {
  border: none;
  background: #fff;
  color: #8a94a6;
  padding: 0 8px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  height: 100%;
}
.tb-icon.active {
  background: #eef2ff;
  color: #4338ca;
}
.panel-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  background: #f5f6fa;
}
.panel-body-inner {
  min-height: 100%;
}
/* 网页预览：iframe 撑满面板高度，只在 iframe 内部滚动，避免出现嵌套滚动条 */
.panel-body.is-webpage {
  overflow: hidden;
  display: flex;
  flex-direction: column;
}
.panel-body.is-webpage .panel-body-inner {
  flex: 1;
  min-height: 0;
  height: 100%;
  display: flex;
  flex-direction: column;
}
.panel-body.is-webpage.device-mobile .panel-body-inner {
  height: calc(100% - 28px);
  min-height: 0;
  flex: none;
  margin: 14px auto;
}
.panel-body.device-mobile .panel-body-inner {
  width: 375px;
  margin: 14px auto;
  border: 1px solid var(--border-color);
  border-radius: 16px;
  overflow: hidden;
  background: #fff;
  box-shadow: 0 8px 24px rgba(31, 36, 48, 0.1);
  min-height: calc(100% - 28px);
}
.panel-body.is-webpage.device-mobile .panel-body-inner {
  min-height: 0;
}
.panel-empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #98a2b3;
  font-size: 13px;
}
@media (max-width: 1100px) {
  .artifact-panel {
    width: 380px;
    min-width: 380px;
  }
}
@media (max-width: 900px) {
  .artifact-panel {
    position: absolute;
    top: 0;
    right: 0;
    bottom: 0;
    width: min(86%, 520px);
    min-width: 0;
    z-index: 40;
    box-shadow: -8px 0 24px rgba(31, 36, 48, 0.14);
  }
  .artifact-panel.expanded {
    width: 100%;
  }
}
</style>
