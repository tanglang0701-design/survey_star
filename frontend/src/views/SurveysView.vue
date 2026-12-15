<template>
  <div class="page-container surveys-page">
    <div class="page-head flex-between wrap">
      <div>
        <h1 class="page-title">我的问卷</h1>
        <p class="muted page-sub">创建并管理你的问卷、考试与展示型网页</p>
      </div>
      <el-button type="primary" size="large" class="create-btn" @click="openCreate">
        <el-icon><Plus /></el-icon>新建问卷
      </el-button>
    </div>

    <div class="filter-bar card">
      <el-input
        v-model="keyword"
        placeholder="搜索问卷标题"
        clearable
        class="search-input"
        @keyup.enter="onFilterChange"
        @clear="onFilterChange"
      >
        <template #prefix><el-icon><Search /></el-icon></template>
      </el-input>
      <el-select v-model="typeFilter" placeholder="全部类型" clearable class="filter-select" @change="onFilterChange">
        <el-option label="普通问卷" value="normal" />
        <el-option label="考试" value="exam" />
        <el-option label="网页" value="webpage" />
      </el-select>
      <el-select v-model="statusFilter" placeholder="全部状态" clearable class="filter-select" @change="onFilterChange">
        <el-option label="草稿" value="draft" />
        <el-option label="已发布" value="published" />
        <el-option label="已关闭" value="closed" />
      </el-select>
      <el-button @click="load">
        <el-icon><Refresh /></el-icon>刷新
      </el-button>
    </div>

    <div v-loading="loading" class="list-area">
      <!-- 桌面端表格 -->
      <div v-if="!isMobile && list.length" class="card table-card">
        <el-table :data="list" style="width: 100%">
          <el-table-column label="问卷" min-width="260">
            <template #default="{ row }">
              <div class="title-cell" @click="goDesign(row.id)">
                <div class="title-text">{{ row.title }}</div>
                <div v-if="row.description" class="desc-text muted">{{ row.description }}</div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="类型" width="100">
            <template #default="{ row }">
              <el-tag effect="plain" type="info">{{ SURVEY_TYPE_LABELS[row.type] }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="(STATUS_TAG_TYPES[row.status] as any)" effect="light">{{ STATUS_LABELS[row.status] }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="答卷数" width="90" align="center">
            <template #default="{ row }">
              <span class="count-num" :class="{ zero: !row.response_count }">{{ row.response_count }}</span>
            </template>
          </el-table-column>
          <el-table-column label="更新时间" width="160">
            <template #default="{ row }">
              <span class="muted time-text">{{ fmtDate(row.updated_at) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" min-width="300" fixed="right">
            <template #default="{ row }">
              <div class="row-actions">
                <el-button link type="primary" @click="goDesign(row.id)">设计</el-button>
                <el-button link type="primary" @click="goStats(row.id)">统计</el-button>
                <el-button link type="primary" @click="goResponses(row.id)">答卷</el-button>
                <el-button v-if="row.status === 'published'" link type="primary" @click="openShare(row)">分享</el-button>
                <el-button v-if="row.status !== 'published'" link type="success" @click="publishRow(row)">
                  {{ row.status === 'closed' ? '重新发布' : '发布' }}
                </el-button>
                <el-button v-else link type="warning" @click="closeRow(row)">关闭</el-button>
                <el-dropdown trigger="click" @command="(cmd: string) => onMore(cmd, row)">
                  <el-button link type="primary">
                    更多<el-icon><ArrowDown /></el-icon>
                  </el-button>
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item command="duplicate">复制问卷</el-dropdown-item>
                      <el-dropdown-item command="visit" :disabled="row.status !== 'published'">访问问卷</el-dropdown-item>
                      <el-dropdown-item command="delete" divided>删除问卷</el-dropdown-item>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
              </div>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <!-- 移动端卡片 -->
      <div v-else-if="isMobile && list.length" class="mobile-list">
        <div v-for="row in list" :key="row.id" class="mobile-card card">
          <div class="mc-head">
            <div class="title-text" @click="goDesign(row.id)">{{ row.title }}</div>
            <el-tag :type="(STATUS_TAG_TYPES[row.status] as any)" size="small">{{ STATUS_LABELS[row.status] }}</el-tag>
          </div>
          <div class="mc-meta muted">
            <el-tag size="small" effect="plain" type="info">{{ SURVEY_TYPE_LABELS[row.type] }}</el-tag>
            <span>{{ row.response_count }} 份答卷</span>
            <span>{{ fmtDate(row.updated_at) }}</span>
          </div>
          <div class="mc-actions">
            <el-button size="small" type="primary" plain @click="goDesign(row.id)">设计</el-button>
            <el-button size="small" plain @click="goStats(row.id)">统计</el-button>
            <el-button size="small" plain @click="goResponses(row.id)">答卷</el-button>
            <el-button v-if="row.status === 'published'" size="small" plain @click="openShare(row)">分享</el-button>
            <el-dropdown trigger="click" @command="(cmd: string) => onMore(cmd, row)">
              <el-button size="small" plain>更多<el-icon><ArrowDown /></el-icon></el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item v-if="row.status !== 'published'" command="publish">
                    {{ row.status === 'closed' ? '重新发布' : '发布' }}
                  </el-dropdown-item>
                  <el-dropdown-item v-else command="close">关闭问卷</el-dropdown-item>
                  <el-dropdown-item command="duplicate">复制问卷</el-dropdown-item>
                  <el-dropdown-item command="delete" divided>删除问卷</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>
        </div>
      </div>

      <div v-else-if="!loading" class="empty-state card">
        <div class="empty-emoji">📊</div>
        <div class="empty-title">{{ hasFilter ? '没有找到匹配的问卷' : '还没有问卷' }}</div>
        <div class="muted empty-sub">{{ hasFilter ? '试试调整搜索词或筛选条件' : '点击「新建问卷」，开始创建你的第一份问卷吧' }}</div>
        <el-button v-if="!hasFilter" type="primary" class="mt-16" @click="openCreate">
          <el-icon><Plus /></el-icon>新建问卷
        </el-button>
      </div>

      <div v-if="total > pageSize" class="pager">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          background
          layout="prev, pager, next, total"
          @current-change="load"
        />
      </div>
    </div>

    <!-- 新建问卷弹窗 -->
    <el-dialog v-model="createVisible" title="新建问卷" width="min(680px, 94vw)" align-center>
      <p class="muted create-tip">请选择要创建的类型，创建后进入编辑器设计内容。</p>
      <div class="type-cards">
        <div
          v-for="t in createTypes"
          :key="t.value"
          class="type-card"
          :class="{ active: newType === t.value }"
          @click="newType = t.value"
        >
          <div class="type-icon" :style="{ background: t.bg }">
            <el-icon :size="24"><component :is="t.icon" /></el-icon>
          </div>
          <div class="type-name">{{ t.label }}</div>
          <div class="type-desc muted">{{ t.desc }}</div>
          <div class="type-feats">
            <span v-for="f in t.feats" :key="f" class="feat-chip">{{ f }}</span>
          </div>
        </div>
      </div>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="confirmCreate">创建并开始设计</el-button>
      </template>
    </el-dialog>

    <ShareDialog v-model="shareVisible" :url="shareUrl" :title="shareTitle" />
  </div>
</template>

<script setup lang="ts">
import { computed, markRaw, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Document, EditPen, Monitor } from '@element-plus/icons-vue'
import { surveyApi } from '@/api'
import type { SurveySummary } from '@/types'
import {
  STATUS_LABELS,
  STATUS_TAG_TYPES,
  SURVEY_TYPE_LABELS,
  fmtDate,
} from '@/utils/helpers'
import ShareDialog from '@/components/ShareDialog.vue'

const router = useRouter()

const loading = ref(false)
const list = ref<SurveySummary[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 9
const keyword = ref('')
const typeFilter = ref('')
const statusFilter = ref('')

const isMobile = ref(window.innerWidth <= 820)
function onResize() {
  isMobile.value = window.innerWidth <= 820
}

const hasFilter = computed(() => !!(keyword.value.trim() || typeFilter.value || statusFilter.value))

const createVisible = ref(false)
const creating = ref(false)
const newType = ref('normal')
const createTypes = [
  {
    value: 'normal',
    label: '普通问卷',
    desc: '收集意见、调查统计，支持 15 种题型与分页、矩阵、表格等组件',
    bg: 'linear-gradient(135deg, #6366f1, #818cf8)',
    icon: markRaw(Document),
    feats: ['单选/多选/填空', '矩阵与表格', '数据统计与导出'],
  },
  {
    value: 'exam',
    label: '考试',
    desc: '在线测验与考试，支持自动判分、人工阅卷、限时与乱序',
    bg: 'linear-gradient(135deg, #f59e0b, #f97316)',
    icon: markRaw(EditPen),
    feats: ['客观题自动判分', '主观题阅卷', '限时与乱序'],
  },
  {
    value: 'webpage',
    label: '网页',
    desc: '展示型落地页，由标题、富文本、图片、按钮等区块拼装，无作答',
    bg: 'linear-gradient(135deg, #8b5cf6, #a855f7)',
    icon: markRaw(Monitor),
    feats: ['标题/富文本', '图片与按钮', '响应式展示'],
  },
]

const shareVisible = ref(false)
const shareUrl = ref('')
const shareTitle = ref('')

onMounted(() => {
  window.addEventListener('resize', onResize)
  load()
})
onBeforeUnmount(() => window.removeEventListener('resize', onResize))

async function load() {
  loading.value = true
  try {
    const data = await surveyApi.list({
      page: page.value,
      page_size: pageSize,
      keyword: keyword.value.trim() || undefined,
      type: typeFilter.value || undefined,
      status: statusFilter.value || undefined,
    })
    list.value = data.items
    total.value = data.total
  } catch (e: any) {
    ElMessage.error(e.message || '加载失败')
  } finally {
    loading.value = false
  }
}

function onFilterChange() {
  page.value = 1
  load()
}

function openCreate() {
  newType.value = 'normal'
  createVisible.value = true
}

async function confirmCreate() {
  creating.value = true
  try {
    const data = await surveyApi.create({ type: newType.value })
    createVisible.value = false
    ElMessage.success('创建成功，开始设计吧')
    router.push(`/surveys/${data.id}/design`)
  } catch (e: any) {
    ElMessage.error(e.message || '创建失败')
  } finally {
    creating.value = false
  }
}

function goDesign(id: number) {
  router.push(`/surveys/${id}/design`)
}
function goStats(id: number) {
  router.push(`/surveys/${id}/stats`)
}
function goResponses(id: number) {
  router.push(`/surveys/${id}/responses`)
}

function openShare(row: SurveySummary) {
  if (row.status !== 'published') {
    ElMessage.warning('请先发布问卷再分享')
    return
  }
  shareUrl.value = `${location.origin}/f/${row.slug}`
  shareTitle.value = row.title
  shareVisible.value = true
}

async function publishRow(row: SurveySummary) {
  try {
    if (row.status === 'closed') await surveyApi.reopen(row.id)
    else await surveyApi.publish(row.id)
    ElMessage.success('发布成功')
    load()
  } catch (e: any) {
    ElMessage.error(e.message || '发布失败')
  }
}

async function closeRow(row: SurveySummary) {
  try {
    await ElMessageBox.confirm('关闭后填写者将无法继续提交答卷，确定关闭吗？', '关闭问卷', {
      type: 'warning',
      confirmButtonText: '确定关闭',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }
  try {
    await surveyApi.close(row.id)
    ElMessage.success('问卷已关闭')
    load()
  } catch (e: any) {
    ElMessage.error(e.message || '操作失败')
  }
}

async function duplicateRow(row: SurveySummary) {
  try {
    await surveyApi.duplicate(row.id)
    ElMessage.success('已复制为新草稿')
    load()
  } catch (e: any) {
    ElMessage.error(e.message || '复制失败')
  }
}

async function deleteRow(row: SurveySummary) {
  const extra =
    row.response_count > 0
      ? `该问卷已有 ${row.response_count} 份答卷，删除问卷会同时删除全部答卷与统计数据，且不可恢复。`
      : '删除后不可恢复。'
  try {
    await ElMessageBox.confirm(`确定删除「${row.title}」吗？${extra}`, '删除问卷', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      confirmButtonClass: 'el-button--danger',
    })
  } catch {
    return
  }
  try {
    await surveyApi.remove(row.id)
    ElMessage.success('已删除')
    if (list.value.length === 1 && page.value > 1) page.value -= 1
    load()
  } catch (e: any) {
    ElMessage.error(e.message || '删除失败')
  }
}

function openVisit(row: SurveySummary) {
  if (row.status !== 'published') {
    ElMessage.warning('请先发布问卷再访问')
    return
  }
  window.open(`${location.origin}/f/${row.slug}`, '_blank', 'noopener')
}

function onMore(cmd: string, row: SurveySummary) {
  if (cmd === 'duplicate') duplicateRow(row)
  else if (cmd === 'delete') deleteRow(row)
  else if (cmd === 'visit') openVisit(row)
  else if (cmd === 'publish') publishRow(row)
  else if (cmd === 'close') closeRow(row)
}
</script>

<style scoped>
.surveys-page {
  padding-top: 28px;
}
.page-head {
  margin-bottom: 18px;
}
.page-title {
  margin: 0 0 6px;
  font-size: 26px;
}
.page-sub {
  margin: 0;
  font-size: 14px;
}
.create-btn {
  background: linear-gradient(120deg, #5452d6, #7c3aed);
  border: none;
  font-weight: 600;
  box-shadow: 0 6px 16px rgba(84, 82, 214, 0.25);
}
.filter-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 16px;
  flex-wrap: wrap;
}
.search-input {
  width: 260px;
  max-width: 100%;
}
.filter-select {
  width: 140px;
}
.list-area {
  margin-top: 16px;
  min-height: 200px;
}
.table-card {
  overflow: hidden;
}
.title-cell {
  cursor: pointer;
}
.title-text {
  font-weight: 600;
  font-size: 15px;
  color: var(--text-main);
  line-height: 1.5;
  word-break: break-word;
}
.title-cell:hover .title-text {
  color: var(--brand-600);
}
.desc-text {
  font-size: 12px;
  margin-top: 2px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 340px;
}
.count-num {
  font-weight: 700;
  color: var(--brand-600);
  font-size: 16px;
}
.count-num.zero {
  color: #b0b7c9;
  font-weight: 500;
}
.time-text {
  font-size: 13px;
}
.row-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 2px 4px;
}
.row-actions .el-button + .el-button {
  margin-left: 4px;
}
.pager {
  display: flex;
  justify-content: center;
  margin-top: 22px;
}
.empty-state {
  padding: 64px 20px;
  text-align: center;
}
.empty-emoji {
  font-size: 44px;
  margin-bottom: 10px;
}
.empty-title {
  font-size: 18px;
  font-weight: 600;
  margin-bottom: 6px;
}
.empty-sub {
  font-size: 14px;
}
.mobile-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.mobile-card {
  padding: 16px 14px;
}
.mc-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 8px;
}
.mc-head .title-text {
  flex: 1;
}
.mc-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 12px;
  margin-bottom: 12px;
}
.mc-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.mc-actions .el-button {
  margin: 0;
}
.create-tip {
  margin: 0 0 14px;
  font-size: 14px;
}
.type-cards {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}
.type-card {
  border: 1.5px solid var(--border-color);
  border-radius: 14px;
  padding: 16px 14px;
  cursor: pointer;
  transition: all 0.15s;
  background: #fff;
}
.type-card:hover {
  border-color: var(--brand-400);
  box-shadow: 0 6px 18px rgba(84, 82, 214, 0.1);
}
.type-card.active {
  border-color: var(--brand-500);
  background: var(--brand-50);
  box-shadow: 0 6px 18px rgba(84, 82, 214, 0.14);
}
.type-icon {
  width: 44px;
  height: 44px;
  border-radius: 12px;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 10px;
}
.type-name {
  font-size: 16px;
  font-weight: 700;
  margin-bottom: 6px;
}
.type-desc {
  font-size: 12px;
  line-height: 1.6;
  margin-bottom: 10px;
  min-height: 58px;
}
.type-feats {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.feat-chip {
  font-size: 11px;
  color: var(--brand-600);
  background: #eef0ff;
  border-radius: 6px;
  padding: 2px 6px;
}
@media (max-width: 820px) {
  .search-input {
    width: 100%;
  }
  .filter-select {
    flex: 1;
    width: auto;
    min-width: 110px;
  }
  .page-title {
    font-size: 22px;
  }
  .create-tip {
    font-size: 13px;
  }
  .type-cards {
    grid-template-columns: 1fr;
  }
  .type-desc {
    min-height: 0;
  }
}
</style>
