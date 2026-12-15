<template>
  <div class="page-container stats-page">
    <div class="stats-top card">
      <div class="stats-top-left">
        <el-button text circle title="返回我的问卷" @click="router.push('/surveys')">
          <el-icon :size="18"><ArrowLeft /></el-icon>
        </el-button>
        <div class="stats-title-box">
          <div class="stats-title">{{ survey?.title || '数据统计' }}</div>
          <div class="stats-tags">
            <el-tag v-if="survey" size="small" type="info" effect="plain">{{ SURVEY_TYPE_LABELS[survey.type] }}</el-tag>
            <el-tag v-if="survey" size="small" :type="(STATUS_TAG_TYPES[survey.status] as any)">{{ STATUS_LABELS[survey.status] }}</el-tag>
            <span v-if="survey" class="muted small">创建于 {{ fmtDate(survey.created_at) }}</span>
          </div>
        </div>
      </div>
      <div class="stats-actions">
        <el-button :loading="loading" @click="load">
          <el-icon><Refresh /></el-icon><span class="btn-text">刷新</span>
        </el-button>
        <el-button @click="router.push(`/surveys/${surveyId}/responses`)">
          <el-icon><List /></el-icon><span class="btn-text">答卷明细</span>
        </el-button>
        <el-button :loading="exporting === 'xlsx'" @click="exportFile('xlsx')">
          <el-icon><Download /></el-icon><span class="btn-text">导出 Excel</span>
        </el-button>
        <el-button :loading="exporting === 'csv'" @click="exportFile('csv')">导出 CSV</el-button>
      </div>
    </div>

    <div v-if="loading && !stats" class="stats-skeleton card">
      <el-skeleton :rows="8" animated />
    </div>

    <template v-else-if="stats && survey">
      <!-- 概览卡片 -->
      <div class="overview-grid">
        <div class="ov-card card">
          <div class="ov-label">回收答卷数</div>
          <div class="ov-value brand">{{ stats.overview.response_count }}</div>
          <div class="ov-sub muted">最近提交：{{ fmtDate(stats.overview.last_submitted_at) }}</div>
        </div>
        <template v-if="survey.type === 'exam'">
          <div class="ov-card card">
            <div class="ov-label">平均分</div>
            <div class="ov-value">{{ fmtScore(stats.overview.avg_score) }}<span class="ov-unit">/ {{ fmtScore(stats.overview.total_full_score) }}</span></div>
            <div class="ov-sub muted">最高 {{ fmtScore(stats.overview.max_score) }} · 最低 {{ fmtScore(stats.overview.min_score) }}</div>
          </div>
          <div v-if="stats.overview.has_pass_line" class="ov-card card">
            <div class="ov-label">及格率</div>
            <div class="ov-value">{{ stats.overview.pass_rate }}<span class="ov-unit">%</span></div>
            <div class="ov-sub muted">及格 {{ stats.overview.passed_count }} 人 · 及格线 {{ fmtScore(survey.settings?.pass_score || 0) }} 分</div>
          </div>
          <div class="ov-card card">
            <div class="ov-label">待阅卷</div>
            <div class="ov-value" :class="{ warn: stats.overview.pending_grading > 0 }">{{ stats.overview.pending_grading }}</div>
            <div class="ov-sub muted">
              <el-button v-if="stats.overview.pending_grading > 0" link type="primary" size="small" @click="router.push(`/surveys/${surveyId}/responses?status=grading`)">
                前往阅卷
              </el-button>
              <span v-else>所有主观题均已阅卷</span>
            </div>
          </div>
        </template>
        <template v-else>
          <div class="ov-card card">
            <div class="ov-label">题目数</div>
            <div class="ov-value">{{ stats.questions.length }}</div>
            <div class="ov-sub muted">含全部作答题目</div>
          </div>
        </template>
      </div>

      <!-- 考试分数分布 -->
      <div v-if="survey.type === 'exam'" class="card dist-card">
        <div class="section-title">分数分布（按得分率）</div>
        <EChart v-if="stats.overview.response_count > 0" :option="scoreDistOption" :height="240" />
        <div v-else class="muted empty-inline">暂无答卷数据</div>
      </div>

      <!-- 空状态 -->
      <div v-if="stats.overview.response_count === 0" class="card empty-state">
        <div class="empty-emoji">📭</div>
        <div class="empty-title">还没有收到答卷</div>
        <div class="muted">{{ survey.status === 'published' ? '复制分享链接发给填写者，收到答卷后这里会自动展示统计结果。' : '请先发布问卷并分享给填写者。' }}</div>
        <div class="mt-16">
          <el-button v-if="survey.status === 'published'" type="primary" plain @click="shareVisible = true">分享问卷</el-button>
          <el-button v-else type="primary" @click="router.push(`/surveys/${surveyId}/design`)">去发布问卷</el-button>
        </div>
      </div>

      <!-- 各题统计 -->
      <template v-else>
        <div class="section-title q-section-title">各题统计</div>
        <div class="q-stats-list">
          <QuestionStats
            v-for="(q, i) in stats.questions"
            :key="q.id"
            :stat="q"
            :index="i + 1"
            :is-exam="survey.type === 'exam'"
          />
        </div>
      </template>
    </template>

    <el-alert v-else-if="errorMsg" type="error" :closable="false" show-icon :title="errorMsg" />

    <ShareDialog v-if="survey" v-model="shareVisible" :url="shareUrl" :title="survey.title" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { surveyApi } from '@/api'
import {
  STATUS_LABELS,
  STATUS_TAG_TYPES,
  SURVEY_TYPE_LABELS,
  fmtDate,
  fmtScore,
} from '@/utils/helpers'
import EChart from '@/components/EChart.vue'
import QuestionStats from '@/components/stats/QuestionStats.vue'
import ShareDialog from '@/components/ShareDialog.vue'

const route = useRoute()
const router = useRouter()
const surveyId = Number(route.params.id)

const loading = ref(false)
const survey = ref<any>(null)
const stats = ref<any>(null)
const errorMsg = ref('')
const exporting = ref<'' | 'xlsx' | 'csv'>('')
const shareVisible = ref(false)

const shareUrl = computed(() => (survey.value ? `${location.origin}/f/${survey.value.slug}` : ''))

const scoreDistOption = computed(() => {
  const buckets = stats.value?.overview?.score_distribution || []
  const counts = buckets.map((b: any) => b.count)
  const total = counts.reduce((a: number, b: number) => a + b, 0)
  return {
    grid: { left: 10, right: 16, top: 26, bottom: 8, containLabel: true },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(91, 91, 214, 0.06)' } },
      backgroundColor: '#1f2430',
      borderWidth: 0,
      textStyle: { color: '#fff', fontSize: 12 },
      formatter: (params: any) => {
        const p = Array.isArray(params) ? params[0] : params
        const pct = total ? Math.round((p.value / total) * 1000) / 10 : 0
        return `${p.name} 得分率：${p.value} 人（${pct}%）`
      },
    },
    xAxis: {
      type: 'category',
      data: buckets.map((b: any) => b.label),
      axisLine: { lineStyle: { color: '#dfe3ee' } },
      axisTick: { show: false },
      axisLabel: { color: '#667085', fontSize: 12 },
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      splitLine: { lineStyle: { color: '#eef0f6' } },
      axisLabel: { color: '#667085', fontSize: 11 },
    },
    series: [
      {
        type: 'bar',
        data: counts,
        barMaxWidth: 44,
        itemStyle: { color: '#5B5BD6', borderRadius: [4, 4, 0, 0] },
        label: {
          show: true,
          position: 'top',
          color: '#475069',
          fontSize: 12,
          formatter: (p: any) => (p.value ? `${p.value} 人` : ''),
        },
      },
    ],
  }
})

async function load() {
  loading.value = true
  errorMsg.value = ''
  try {
    const [s, st] = await Promise.all([surveyApi.get(surveyId), surveyApi.stats(surveyId)])
    survey.value = s
    stats.value = st
  } catch (e: any) {
    errorMsg.value = e.message || '加载统计失败'
    ElMessage.error(errorMsg.value)
  } finally {
    loading.value = false
  }
}

onMounted(load)

async function exportFile(fmt: 'xlsx' | 'csv') {
  exporting.value = fmt
  try {
    await surveyApi.exportFile(surveyId, fmt)
    ElMessage.success('导出成功')
  } catch (e: any) {
    ElMessage.error(e.message || '导出失败')
  } finally {
    exporting.value = ''
  }
}
</script>

<style scoped>
.stats-page {
  padding-top: 24px;
}
.stats-top {
  padding: 12px 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}
.stats-top-left {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.stats-title {
  font-size: 18px;
  font-weight: 700;
  line-height: 1.4;
  word-break: break-word;
}
.stats-tags {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-top: 4px;
}
.stats-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.stats-skeleton {
  padding: 24px;
}
.overview-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}
.ov-card {
  padding: 16px 18px;
}
.ov-label {
  font-size: 13px;
  color: var(--text-sub);
  margin-bottom: 6px;
}
.ov-value {
  font-size: 28px;
  font-weight: 800;
  color: var(--text-main);
  line-height: 1.2;
  margin-bottom: 6px;
}
.ov-value.brand {
  color: var(--brand-600);
}
.ov-value.warn {
  color: #d97706;
}
.ov-unit {
  font-size: 14px;
  font-weight: 500;
  color: var(--text-sub);
  margin-left: 4px;
}
.ov-sub {
  font-size: 12px;
  line-height: 1.5;
}
.dist-card {
  padding: 18px 20px;
  margin-bottom: 16px;
}
.section-title {
  font-size: 16px;
  font-weight: 700;
  margin-bottom: 12px;
}
.q-section-title {
  margin: 20px 4px 12px;
}
.empty-inline {
  text-align: center;
  padding: 30px 0;
  font-size: 13px;
}
.empty-state {
  padding: 52px 20px;
  text-align: center;
}
.empty-emoji {
  font-size: 40px;
  margin-bottom: 8px;
}
.empty-title {
  font-size: 17px;
  font-weight: 600;
  margin-bottom: 6px;
}
.q-stats-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
@media (max-width: 640px) {
  .stats-page {
    padding-top: 12px;
  }
  .btn-text {
    display: none;
  }
  .ov-card {
    padding: 14px;
  }
  .ov-value {
    font-size: 24px;
  }
  .dist-card {
    padding: 14px 12px;
  }
}
</style>
