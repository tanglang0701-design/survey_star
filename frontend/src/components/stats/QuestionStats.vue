<template>
  <div class="card stat-card">
    <div class="stat-head">
      <div class="stat-title-row">
        <span class="stat-idx">{{ index }}</span>
        <span class="stat-title">{{ plainTitle }}</span>
      </div>
      <div class="stat-tags">
        <el-tag size="small" effect="plain" type="info">{{ TYPE_LABELS[stat.type] || stat.type }}</el-tag>
        <el-tag v-if="stat.is_hidden" size="small" type="info">已隐藏</el-tag>
        <el-tag v-if="isExam && stat.score > 0" size="small" type="warning" effect="plain">
          {{ fmtScore(stat.score) }} 分
        </el-tag>
        <span class="muted stat-answered">已答 {{ stat.answered_count }} / {{ stat.total_count }}</span>
      </div>
    </div>

    <div class="stat-body">
      <!-- 单选 / 下拉 / 判断 / 多选 -->
      <template v-if="['single_choice', 'dropdown', 'true_false', 'multi_choice'].includes(stat.type)">
        <div v-if="isExam && stat.correct_rate !== undefined" class="exam-rate">
          <span class="rate-pill">正确率 {{ stat.correct_rate }}%</span>
          <span class="muted">答对 {{ stat.correct_count }} 人</span>
        </div>
        <div v-if="stat.options && stat.options.length" class="chart-wrap">
          <EChart :option="choiceOption" :height="choiceHeight" />
        </div>
        <div v-else class="muted empty-mini">暂无选项数据</div>
      </template>

      <!-- 排序 -->
      <template v-else-if="stat.type === 'ranking'">
        <div class="table-scroll">
          <table class="stat-table">
            <thead>
              <tr>
                <th>选项</th>
                <th class="num-col">平均排名</th>
                <th class="num-col">首选人数</th>
                <th class="num-col">首选率</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="o in stat.options" :key="o.id" :class="{ 'row-hidden': o.is_hidden }">
                <td>{{ o.label }}<span v-if="o.is_hidden" class="hidden-mark">（已隐藏）</span></td>
                <td class="num-col">{{ o.avg_rank ?? '-' }}</td>
                <td class="num-col">{{ o.first_count }}</td>
                <td class="num-col">{{ o.first_rate }}%</td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>

      <!-- NPS -->
      <template v-else-if="stat.type === 'nps'">
        <div class="nps-summary">
          <div class="nps-main">
            <div class="nps-score">{{ stat.nps_score }}</div>
            <div class="muted small">NPS 净推荐值</div>
          </div>
          <div class="nps-groups">
            <div class="nps-group">
              <div class="ng-val">{{ stat.promoters }}</div>
              <div class="ng-label muted">推荐者 (9–10)</div>
              <div class="ng-rate">{{ stat.promoter_rate }}%</div>
            </div>
            <div class="nps-group">
              <div class="ng-val">{{ stat.neutrals }}</div>
              <div class="ng-label muted">中立者 (7–8)</div>
              <div class="ng-rate">{{ fmtScore((stat.neutrals / (stat.answered_count || 1)) * 100) }}%</div>
            </div>
            <div class="nps-group">
              <div class="ng-val">{{ stat.detractors }}</div>
              <div class="ng-label muted">贬损者 (0–6)</div>
              <div class="ng-rate">{{ stat.detractor_rate }}%</div>
            </div>
          </div>
        </div>
        <div class="chart-wrap">
          <EChart :option="npsOption" :height="210" />
        </div>
      </template>

      <!-- 考试填空题：按空统计 + 文本回答 -->
      <template v-else-if="stat.type === 'fill_blank' && stat.blanks">
        <div class="blank-stats">
          <div v-for="(b, i) in stat.blanks" :key="b.id" class="blank-item">
            <div class="flex-between">
              <span class="blank-name">第 {{ i + 1 }} 空</span>
              <span class="muted small">{{ b.correct_count }} / {{ b.answered_count }} 正确 · 正确率 {{ b.correct_rate }}%</span>
            </div>
            <div class="hbar-track">
              <div class="hbar-fill" :style="{ width: Math.min(100, b.correct_rate) + '%' }"></div>
            </div>
          </div>
        </div>
        <div v-if="stat.texts && stat.texts.length" class="text-list">
          <div v-for="(t, i) in stat.texts" :key="i" class="text-item">
            <span class="text-no">{{ t.no }}</span>
            <span class="text-val">{{ t.text }}</span>
          </div>
        </div>
        <div v-else class="muted empty-mini">暂无作答数据</div>
      </template>

      <!-- 文本类题目 -->
      <template v-else-if="['fill_blank', 'textarea', 'essay', 'datetime', 'text_input'].includes(stat.type)">
        <div v-if="stat.texts && stat.texts.length" class="text-list">
          <div v-for="(t, i) in stat.texts" :key="i" class="text-item">
            <span class="text-no">{{ t.no }}</span>
            <span class="text-val">{{ t.text }}</span>
          </div>
        </div>
        <div v-else class="muted empty-mini">暂无作答数据</div>
        <div v-if="stat.texts_total > (stat.texts ? stat.texts.length : 0)" class="muted small-tip">
          仅展示最近 {{ stat.texts.length }} 条，共 {{ stat.texts_total }} 条作答，完整数据请导出查看。
        </div>
      </template>

      <!-- 矩阵填空 / 表格填空 -->
      <template v-else-if="stat.type === 'matrix_fill' || stat.type === 'table_fill'">
        <div class="split-tables">
          <div class="mini-table-box">
            <div class="mini-table-title">按行统计（填写人数）</div>
            <table class="stat-table">
              <thead>
                <tr><th>行</th><th class="num-col">人数</th><th class="num-col">占比</th></tr>
              </thead>
              <tbody>
                <tr v-for="r in stat.rows" :key="r.id" :class="{ 'row-hidden': r.is_hidden }">
                  <td>{{ r.label }}<span v-if="r.is_hidden" class="hidden-mark">（已隐藏）</span></td>
                  <td class="num-col">{{ r.answered_count }}</td>
                  <td class="num-col">{{ pctOf(r.answered_count) }}%</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="mini-table-box">
            <div class="mini-table-title">按列统计（填写人数）</div>
            <table class="stat-table">
              <thead>
                <tr><th>列</th><th class="num-col">人数</th><th class="num-col">占比</th></tr>
              </thead>
              <tbody>
                <tr v-for="c in stat.columns" :key="c.id" :class="{ 'row-hidden': c.is_hidden }">
                  <td>{{ c.label }}<span v-if="c.is_hidden" class="hidden-mark">（已隐藏）</span></td>
                  <td class="num-col">{{ c.answered_count }}</td>
                  <td class="num-col">{{ pctOf(c.answered_count) }}%</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </template>

      <!-- 矩阵单选 / 矩阵多选 -->
      <template v-else-if="stat.type === 'matrix_single' || stat.type === 'matrix_multi'">
        <div class="matrix-blocks">
          <div v-for="r in stat.rows" :key="r.id" class="matrix-block" :class="{ 'row-hidden': r.is_hidden }">
            <div class="flex-between mb-6">
              <span class="matrix-row-name">{{ r.label }}<span v-if="r.is_hidden" class="hidden-mark">（已隐藏）</span></span>
              <span class="muted small">{{ r.answered_count }} 人作答</span>
            </div>
            <div v-for="o in r.options" :key="o.id" class="hbar-row">
              <span class="hbar-label" :title="o.label">
                {{ o.label }}<span v-if="o.is_hidden" class="hidden-mark">（隐）</span>
              </span>
              <div class="hbar-track">
                <div class="hbar-fill" :style="{ width: Math.min(100, o.percent) + '%' }"></div>
              </div>
              <span class="hbar-val">{{ o.count }} · {{ o.percent }}%</span>
            </div>
          </div>
        </div>
      </template>

      <!-- 表格下拉框 -->
      <template v-else-if="stat.type === 'table_dropdown'">
        <div class="matrix-blocks">
          <div v-for="r in stat.rows" :key="r.id" class="matrix-block" :class="{ 'row-hidden': r.is_hidden }">
            <div class="matrix-row-name mb-6">{{ r.label }}<span v-if="r.is_hidden" class="hidden-mark">（已隐藏）</span></div>
            <div class="td-cols">
              <div v-for="c in r.columns" :key="c.id" class="td-col">
                <div class="td-col-title">{{ c.label }} <span class="muted small">({{ c.answered_count }})</span></div>
                <div v-for="o in c.options" :key="o.id" class="hbar-row">
                  <span class="hbar-label" :title="o.label">{{ o.label }}<span v-if="o.is_hidden" class="hidden-mark">（隐）</span></span>
                  <div class="hbar-track">
                    <div class="hbar-fill" :style="{ width: Math.min(100, o.percent) + '%' }"></div>
                  </div>
                  <span class="hbar-val">{{ o.count }} · {{ o.percent }}%</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </template>

      <div v-else class="muted empty-mini">该题型暂无统计视图</div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { TYPE_LABELS, fmtScore, stripHtml } from '@/utils/helpers'
import EChart from '@/components/EChart.vue'

const props = withDefaults(
  defineProps<{
    stat: any
    index: number
    isExam?: boolean
  }>(),
  { isExam: false },
)

const AXIS_TEXT = '#667085'
const GRID_LINE = '#eef0f6'
const BAR_COLOR = '#5B5BD6'
const MUTED_BAR_COLOR = '#A5ADF0'

const plainTitle = computed(() => stripHtml(props.stat.title) || '（无题干）')

function pctOf(count: number): number {
  const total = props.stat.total_count || 0
  return total ? Math.round((count / total) * 1000) / 10 : 0
}

const choiceHeight = computed(() => {
  const n = (props.stat.options || []).length
  return Math.min(520, Math.max(180, n * 42 + 30))
})

const tooltipBase = {
  backgroundColor: '#1f2430',
  borderWidth: 0,
  padding: [8, 12],
  textStyle: { color: '#ffffff', fontSize: 12 },
  extraCssText: 'border-radius:8px;box-shadow:0 6px 18px rgba(0,0,0,.18);',
}

const choiceOption = computed(() => {
  const options = props.stat.options || []
  const categories = options.map((o: any) => (o.is_hidden ? `${o.label}（已隐藏）` : o.label))
  const values = options.map((o: any) => o.count)
  return {
    grid: { left: 6, right: 112, top: 6, bottom: 6, containLabel: true },
    tooltip: {
      ...tooltipBase,
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(91, 91, 214, 0.06)' } },
      formatter: (params: any) => {
        const p = Array.isArray(params) ? params[0] : params
        const o = options[p.dataIndex]
        if (!o) return ''
        const suffix = props.stat.type === 'multi_choice' ? '人选择' : '票'
        return `<strong>${o.label}</strong><br/>${o.count} ${suffix} · 占比 ${o.percent}%`
      },
    },
    xAxis: {
      type: 'value',
      minInterval: 1,
      splitLine: { lineStyle: { color: GRID_LINE } },
      axisLabel: { color: AXIS_TEXT, fontSize: 11 },
      axisLine: { show: false },
      axisTick: { show: false },
    },
    yAxis: {
      type: 'category',
      inverse: true,
      data: categories,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: '#475069', fontSize: 12, width: 150, overflow: 'truncate' },
    },
    series: [
      {
        type: 'bar',
        data: values,
        barMaxWidth: 20,
        itemStyle: { color: BAR_COLOR, borderRadius: [0, 4, 4, 0] },
        emphasis: { itemStyle: { color: '#4a48c4' } },
        label: {
          show: true,
          position: 'right',
          distance: 6,
          color: '#475069',
          fontSize: 12,
          formatter: (p: any) => {
            const o = options[p.dataIndex]
            return o ? `${o.count} · ${o.percent}%` : ''
          },
        },
      },
    ],
  }
})

const npsOption = computed(() => {
  const dist = props.stat.distribution || []
  return {
    grid: { left: 6, right: 12, top: 15, bottom: 6, containLabel: true },
    tooltip: {
      ...tooltipBase,
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(91, 91, 214, 0.06)' } },
      formatter: (params: any) => {
        const p = Array.isArray(params) ? params[0] : params
        return `评分 ${p.name} 分：${p.value} 人`
      },
    },
    xAxis: {
      type: 'category',
      data: dist.map((d: any) => String(d.score)),
      axisLine: { lineStyle: { color: '#dfe3ee' } },
      axisTick: { show: false },
      axisLabel: { color: AXIS_TEXT, fontSize: 11 },
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      splitLine: { lineStyle: { color: GRID_LINE } },
      axisLabel: { color: AXIS_TEXT, fontSize: 11 },
    },
    series: [
      {
        type: 'bar',
        data: dist.map((d: any, i: number) => ({
          value: d.count,
          itemStyle: {
            color: i >= 9 ? BAR_COLOR : i >= 7 ? '#8B8DE8' : MUTED_BAR_COLOR,
            borderRadius: [4, 4, 0, 0],
          },
        })),
        barMaxWidth: 26,
        label: {
          show: true,
          position: 'top',
          color: '#475069',
          fontSize: 11,
          formatter: (p: any) => (p.value ? String(p.value) : ''),
        },
      },
    ],
  }
})
</script>

<style scoped>
.stat-card {
  padding: 18px 20px;
}
.stat-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}
.stat-title-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  flex: 1;
  min-width: 200px;
}
.stat-idx {
  flex: none;
  min-width: 24px;
  height: 24px;
  border-radius: 7px;
  background: var(--brand-100);
  color: var(--brand-600);
  font-size: 12px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-top: 1px;
}
.stat-title {
  font-size: 15px;
  font-weight: 600;
  line-height: 1.6;
  word-break: break-word;
}
.stat-tags {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.stat-answered {
  font-size: 12px;
}
.chart-wrap {
  margin-top: 4px;
}
.exam-rate {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
  font-size: 13px;
}
.rate-pill {
  font-size: 12px;
  font-weight: 600;
  color: #047857;
  background: #d1fae5;
  border-radius: 6px;
  padding: 2px 8px;
}
.empty-mini {
  font-size: 13px;
  padding: 16px 0;
  text-align: center;
}
.small {
  font-size: 12px;
}
.small-tip {
  font-size: 12px;
  margin-top: 8px;
}
.hidden-mark {
  color: #98a2b3;
  font-size: 12px;
}
.row-hidden {
  opacity: 0.65;
}

/* 表格 */
.table-scroll {
  overflow-x: auto;
}
.stat-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}
.stat-table th,
.stat-table td {
  padding: 8px 10px;
  border-bottom: 1px solid #eef0f6;
  text-align: left;
}
.stat-table th {
  color: var(--text-sub);
  font-weight: 600;
  background: #fafbff;
  white-space: nowrap;
}
.stat-table .num-col {
  text-align: right;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}
.stat-table tbody tr:last-child td {
  border-bottom: none;
}

/* NPS */
.nps-summary {
  display: flex;
  align-items: center;
  gap: 20px;
  flex-wrap: wrap;
  margin-bottom: 10px;
  background: #f8f9ff;
  border-radius: 12px;
  padding: 14px 16px;
}
.nps-main {
  text-align: center;
  padding-right: 20px;
  border-right: 1px solid #e6e8f5;
  min-width: 96px;
}
.nps-score {
  font-size: 34px;
  font-weight: 800;
  color: var(--brand-600);
  line-height: 1.1;
}
.nps-groups {
  display: flex;
  gap: 24px;
  flex-wrap: wrap;
  flex: 1;
}
.ng-val {
  font-size: 20px;
  font-weight: 700;
}
.ng-label {
  font-size: 12px;
  margin: 2px 0;
}
.ng-rate {
  font-size: 13px;
  font-weight: 600;
  color: var(--brand-600);
}

/* 文本 */
.text-list {
  max-height: 300px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.text-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  background: #fafbfc;
  border-radius: 8px;
  padding: 8px 10px;
  font-size: 13px;
  line-height: 1.6;
}
.text-no {
  flex: none;
  min-width: 22px;
  height: 20px;
  border-radius: 6px;
  background: #eef0f6;
  color: #667085;
  font-size: 11px;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-top: 1px;
}
.text-val {
  white-space: pre-wrap;
  word-break: break-word;
  flex: 1;
}

/* 进度条行 */
.blank-stats {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-bottom: 14px;
}
.blank-name {
  font-size: 13px;
  font-weight: 600;
}
.hbar-track {
  height: 10px;
  border-radius: 4px;
  background: #eef0f6;
  overflow: hidden;
  margin-top: 5px;
  flex: 1;
}
.hbar-fill {
  height: 100%;
  border-radius: 4px;
  background: var(--brand-500);
  transition: width 0.3s;
}
.hbar-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 6px;
  font-size: 13px;
}
.hbar-row .hbar-track {
  margin-top: 0;
}
.hbar-label {
  flex: none;
  width: 130px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: #475069;
}
.hbar-val {
  flex: none;
  width: 94px;
  text-align: right;
  color: #475069;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

/* 矩阵 */
.split-tables {
  display: flex;
  gap: 16px;
  flex-wrap: wrap;
}
.mini-table-box {
  flex: 1;
  min-width: 240px;
}
.mini-table-title {
  font-size: 13px;
  font-weight: 600;
  color: #475069;
  margin-bottom: 6px;
}
.matrix-blocks {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.matrix-block {
  background: #fafbff;
  border: 1px solid #eef0f8;
  border-radius: 10px;
  padding: 12px;
}
.matrix-row-name {
  font-size: 14px;
  font-weight: 600;
}
.mb-6 {
  margin-bottom: 8px;
}
.td-cols {
  display: flex;
  gap: 18px;
  flex-wrap: wrap;
}
.td-col {
  flex: 1;
  min-width: 220px;
}
.td-col-title {
  font-size: 13px;
  font-weight: 600;
  color: #475069;
  margin-bottom: 6px;
}
@media (max-width: 640px) {
  .stat-card {
    padding: 14px 12px;
  }
  .hbar-label {
    width: 96px;
  }
  .hbar-val {
    width: 80px;
  }
  .nps-main {
    border-right: none;
    padding-right: 0;
  }
}
</style>
