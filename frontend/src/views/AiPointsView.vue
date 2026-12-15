<template>
  <div class="page-container points-page">
    <h1 class="page-title">AI 点数</h1>
    <p class="muted page-sub">查看你的 AI 点数余额与消费记录</p>

    <div class="balance-card">
      <div class="balance-deco b1"></div>
      <div class="balance-deco b2"></div>
      <div class="balance-left">
        <div class="balance-label"><el-icon><StarFilled /></el-icon>当前 AI 点数余额</div>
        <div class="balance-value">
          <span v-if="loadingAccount" class="balance-loading">—</span>
          <span v-else>{{ account?.balance ?? 0 }}</span>
        </div>
        <div class="balance-note">AI 点数将用于后续 AI 功能消耗，当前暂未开放消费场景；后续的每次点数变动都会记录在下方流水中。</div>
      </div>
      <div class="balance-right">
        <img src="/logo.png" alt="surveyStar" class="balance-logo" />
        <el-button class="refresh-btn" :loading="loadingAccount" @click="loadAll">
          <el-icon><Refresh /></el-icon>刷新
        </el-button>
      </div>
    </div>

    <div class="card tx-card">
      <div class="tx-head flex-between">
        <h2 class="card-title">点数变动记录</h2>
        <span class="muted small">共 {{ total }} 条</span>
      </div>

      <div v-loading="loadingTx">
        <div v-if="!loadingTx && list.length === 0" class="empty-state">
          <div class="empty-emoji">🪙</div>
          <div class="empty-title">暂无点数变动记录</div>
          <div class="muted small">点数赠送、消费、退还等记录会展示在这里</div>
        </div>

        <template v-else>
          <div class="table-wrap">
            <table class="tx-table">
              <thead>
                <tr>
                  <th>时间</th>
                  <th>类型</th>
                  <th class="num-col">变动数量</th>
                  <th class="num-col">变动后余额</th>
                  <th>备注</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="tx in list" :key="tx.id">
                  <td class="time-col">{{ fmtDate(tx.created_at) }}</td>
                  <td>
                    <el-tag :type="(typeMeta(tx.type).tag as any)" size="small" effect="light">
                      {{ typeMeta(tx.type).label }}
                    </el-tag>
                  </td>
                  <td class="num-col" :class="tx.change_amount > 0 ? 'plus' : 'minus'">
                    {{ tx.change_amount > 0 ? '+' : '' }}{{ tx.change_amount }}
                  </td>
                  <td class="num-col">{{ tx.balance_after }}</td>
                  <td class="remark-col">{{ tx.remark || '-' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-if="total > pageSize" class="pager">
            <el-pagination
              v-model:current-page="page"
              :page-size="pageSize"
              :total="total"
              background
              layout="prev, pager, next, total"
              @current-change="loadTransactions"
            />
          </div>
        </template>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { aiPointsApi } from '@/api'
import { fmtDate } from '@/utils/helpers'

const account = ref<{ balance: number; updated_at: string | null } | null>(null)
const loadingAccount = ref(false)
const list = ref<any[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 10
const loadingTx = ref(false)

const TYPE_META: Record<string, { label: string; tag: string }> = {
  grant: { label: '增加', tag: 'success' },
  consume: { label: '消费', tag: 'warning' },
  refund: { label: '退还', tag: 'primary' },
  adjust: { label: '调整', tag: 'info' },
}
function typeMeta(type: string) {
  return TYPE_META[type] || { label: type, tag: 'info' }
}

async function loadAccount() {
  loadingAccount.value = true
  try {
    account.value = await aiPointsApi.account()
  } catch (e: any) {
    ElMessage.error(e.message || '加载余额失败')
  } finally {
    loadingAccount.value = false
  }
}

async function loadTransactions() {
  loadingTx.value = true
  try {
    const data = await aiPointsApi.transactions({ page: page.value, page_size: pageSize })
    list.value = data.items
    total.value = data.total
  } catch (e: any) {
    ElMessage.error(e.message || '加载流水失败')
  } finally {
    loadingTx.value = false
  }
}

function loadAll() {
  loadAccount()
  loadTransactions()
}

onMounted(loadAll)
</script>

<style scoped>
.points-page {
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
.balance-card {
  position: relative;
  overflow: hidden;
  border-radius: 20px;
  padding: 28px 30px;
  color: #fff;
  background: linear-gradient(120deg, #4f46e5 0%, #6d4ae8 55%, #a855f7 100%);
  box-shadow: 0 12px 30px rgba(84, 82, 214, 0.28);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 18px;
}
.balance-deco {
  position: absolute;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.1);
  pointer-events: none;
}
.balance-deco.b1 {
  width: 220px;
  height: 220px;
  right: -50px;
  top: -90px;
}
.balance-deco.b2 {
  width: 160px;
  height: 160px;
  right: 160px;
  bottom: -100px;
  background: rgba(255, 255, 255, 0.07);
}
.balance-left {
  position: relative;
  z-index: 1;
  min-width: 0;
}
.balance-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  opacity: 0.92;
  margin-bottom: 6px;
}
.balance-value {
  font-size: 52px;
  font-weight: 800;
  line-height: 1.1;
  margin-bottom: 10px;
  font-variant-numeric: tabular-nums;
}
.balance-loading {
  opacity: 0.6;
}
.balance-note {
  font-size: 13px;
  line-height: 1.7;
  opacity: 0.86;
  max-width: 560px;
}
.balance-right {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  flex: none;
}
.balance-logo {
  width: 64px;
  height: 64px;
  border-radius: 16px;
  box-shadow: 0 6px 18px rgba(30, 27, 75, 0.3);
}
.refresh-btn {
  background: rgba(255, 255, 255, 0.16);
  border: 1px solid rgba(255, 255, 255, 0.35);
  color: #fff;
}
.refresh-btn:hover {
  background: rgba(255, 255, 255, 0.26);
  border-color: rgba(255, 255, 255, 0.55);
  color: #fff;
}
.tx-card {
  padding: 20px 22px;
}
.card-title {
  margin: 0;
  font-size: 17px;
}
.tx-head {
  margin-bottom: 12px;
}
.small {
  font-size: 12px;
}
.table-wrap {
  overflow-x: auto;
}
.tx-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
  min-width: 560px;
}
.tx-table th,
.tx-table td {
  padding: 11px 10px;
  border-bottom: 1px solid #eef0f6;
  text-align: left;
  white-space: nowrap;
}
.tx-table th {
  color: var(--text-sub);
  font-weight: 600;
  font-size: 13px;
  background: #fafbff;
}
.tx-table .num-col {
  text-align: right;
  font-variant-numeric: tabular-nums;
}
.tx-table .time-col {
  font-size: 13px;
  color: #475069;
}
.tx-table .remark-col {
  white-space: normal;
  min-width: 160px;
  color: #475069;
}
.plus {
  color: #059669;
  font-weight: 700;
}
.minus {
  color: #dc2626;
  font-weight: 700;
}
.empty-state {
  padding: 46px 16px;
  text-align: center;
}
.empty-emoji {
  font-size: 38px;
  margin-bottom: 8px;
}
.empty-title {
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 6px;
}
.pager {
  display: flex;
  justify-content: center;
  margin-top: 18px;
}
@media (max-width: 640px) {
  .points-page {
    padding-top: 14px;
  }
  .page-title {
    font-size: 22px;
  }
  .balance-card {
    padding: 22px 18px;
    flex-direction: column;
    align-items: flex-start;
  }
  .balance-value {
    font-size: 42px;
  }
  .balance-right {
    flex-direction: row;
    align-self: stretch;
    justify-content: space-between;
  }
  .balance-logo {
    width: 46px;
    height: 46px;
    border-radius: 12px;
  }
  .tx-card {
    padding: 16px 14px;
  }
}
</style>
