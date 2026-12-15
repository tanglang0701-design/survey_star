<template>
  <div class="page-container tokens-page">
    <div class="flex-between page-head">
      <div>
        <h1 class="page-title">API Token</h1>
        <p class="muted page-sub">
          用于在 Claude Code 等外部 AI 客户端中通过 MCP 调用 surveyStar。Token 等价于你的账号权限，请妥善保管。
        </p>
      </div>
      <el-button type="primary" @click="openCreate">
        <el-icon><Plus /></el-icon>新建 Token
      </el-button>
    </div>

    <div class="card usage-card">
      <h2 class="card-title">如何接入 Claude Code</h2>
      <ol class="usage-steps">
        <li>点击右上角「新建 Token」，复制只显示一次的完整 Token（<code>svt_...</code>）。</li>
        <li>
          在终端执行以下命令添加 MCP 服务（先把 <code>svt_xxx</code> 替换为你的 Token）：
          <pre class="code-block">{{ mcpCommand }}</pre>
        </li>
        <li>
          可选：安装 Skill 后体验更好。将仓库中的 <code>skills/surveystar</code> 目录复制到
          <code>~/.claude/skills/</code> 即可。
        </li>
      </ol>
      <p class="muted small">
        Token 明文只在创建成功时显示一次，平台只保存哈希；如怀疑泄露请立即吊销并重新生成。
      </p>
    </div>

    <div class="card token-card">
      <div class="flex-between card-head">
        <h2 class="card-title">我的 Token</h2>
        <span class="muted small">最多保留 10 个有效 Token</span>
      </div>

      <div v-loading="loading">
        <div v-if="!loading && list.length === 0" class="empty-state">
          <div class="empty-emoji">🔑</div>
          <div class="empty-title">还没有 API Token</div>
          <div class="muted small">点击「新建 Token」生成一个，用于配置 MCP 客户端</div>
        </div>

        <div v-else class="table-wrap">
          <table class="token-table">
            <thead>
              <tr>
                <th>名称</th>
                <th>Token 前缀</th>
                <th>创建时间</th>
                <th>过期时间</th>
                <th>最近使用</th>
                <th>状态</th>
                <th class="action-col">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="t in list" :key="t.id">
                <td class="name-col">{{ t.name }}</td>
                <td><code>{{ t.token_prefix }}…</code></td>
                <td>{{ fmtDate(t.created_at) }}</td>
                <td>{{ fmtDate(t.expires_at) }}</td>
                <td>{{ t.last_used_at ? fmtDate(t.last_used_at) : '从未使用' }}</td>
                <td>
                  <el-tag :type="statusMeta(t).tag as any" size="small" effect="light">
                    {{ statusMeta(t).label }}
                  </el-tag>
                </td>
                <td class="action-col">
                  <el-button
                    size="small"
                    type="danger"
                    plain
                    :disabled="!!t.revoked_at"
                    @click="onRevoke(t)"
                  >
                    吊销
                  </el-button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <el-dialog v-model="createVisible" title="新建 API Token" width="440px" :close-on-click-modal="false">
      <el-form label-position="top" @submit.prevent="onCreate">
        <el-form-item label="名称（用于区分用途）">
          <el-input v-model="createForm.name" maxlength="64" placeholder="例如：Claude Code" />
        </el-form-item>
        <el-form-item label="有效期（天）">
          <el-input-number v-model="createForm.expires_in_days" :min="1" :max="365" :step="30" />
          <span class="muted small gap-left">默认 90 天，最长 365 天</span>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="onCreate">生成 Token</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="createdVisible" title="Token 已生成" width="560px" :close-on-click-modal="false">
      <div class="created-warning">
        <el-icon><WarningFilled /></el-icon>
        完整 Token 只显示这一次，请立即复制并妥善保存；关闭后无法再次查看。
      </div>
      <div class="created-token">
        <code>{{ createdToken }}</code>
        <el-button type="primary" plain size="small" @click="copyText(createdToken)">复制</el-button>
      </div>
      <div class="muted small created-tip">在 Claude Code 中配置：</div>
      <pre class="code-block">{{ createdCommand }}</pre>
      <template #footer>
        <el-button type="primary" @click="createdVisible = false">我已保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { tokensApi } from '@/api'
import { fmtDate } from '@/utils/helpers'

interface ApiTokenItem {
  id: number
  name: string
  token_prefix: string
  expires_at: string
  last_used_at: string | null
  revoked_at: string | null
  created_at: string | null
  is_active: boolean
}

const list = ref<ApiTokenItem[]>([])
const loading = ref(false)
const createVisible = ref(false)
const creating = ref(false)
const createForm = reactive({ name: 'Claude Code', expires_in_days: 90 })
const createdVisible = ref(false)
const createdToken = ref('')

const mcpUrl = computed(() => {
  const origin = window.location.origin
  const local =
    origin.includes('127.0.0.1:8000') ||
    origin.includes('localhost:8000') ||
    origin.includes('127.0.0.1:5173') ||
    origin.includes('localhost:5173')
  return local ? 'http://127.0.0.1:8200/mcp' : `${origin}/mcp`
})

const mcpCommand = computed(
  () => `claude mcp add --transport http surveystar ${mcpUrl.value} --header "Authorization: Bearer svt_xxx"`,
)
const createdCommand = computed(
  () => `claude mcp add --transport http surveystar ${mcpUrl.value} --header "Authorization: Bearer ${createdToken.value}"`,
)

function statusMeta(t: ApiTokenItem): { label: string; tag: string } {
  if (t.revoked_at) return { label: '已吊销', tag: 'info' }
  if (!t.is_active) return { label: '已过期', tag: 'warning' }
  return { label: '有效', tag: 'success' }
}

async function load() {
  loading.value = true
  try {
    const data = await tokensApi.list()
    list.value = data.items || []
  } catch (e: any) {
    ElMessage.error(e.message || '加载 Token 失败')
  } finally {
    loading.value = false
  }
}

function openCreate() {
  createForm.name = 'Claude Code'
  createForm.expires_in_days = 90
  createVisible.value = true
}

async function onCreate() {
  const name = createForm.name.trim()
  if (!name) {
    ElMessage.warning('请填写 Token 名称')
    return
  }
  creating.value = true
  try {
    const data = await tokensApi.create({
      name,
      expires_in_days: createForm.expires_in_days,
    })
    createVisible.value = false
    createdToken.value = data.token
    createdVisible.value = true
    await load()
  } catch (e: any) {
    ElMessage.error(e.message || '创建失败')
  } finally {
    creating.value = false
  }
}

async function onRevoke(t: ApiTokenItem) {
  try {
    await ElMessageBox.confirm(
      `吊销后使用「${t.name}」（${t.token_prefix}…）的客户端将立即无法访问，确定吊销吗？`,
      '吊销 Token',
      { confirmButtonText: '确定吊销', cancelButtonText: '取消', type: 'warning' },
    )
  } catch {
    return
  }
  try {
    await tokensApi.revoke(t.id)
    ElMessage.success('已吊销')
    await load()
  } catch (e: any) {
    ElMessage.error(e.message || '吊销失败')
  }
}

async function copyText(text: string) {
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('已复制')
  } catch {
    const ta = document.createElement('textarea')
    ta.value = text
    ta.style.position = 'fixed'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.select()
    try {
      document.execCommand('copy')
      ElMessage.success('已复制')
    } catch {
      ElMessage.error('复制失败，请手动选择复制')
    }
    ta.remove()
  }
}

onMounted(load)
</script>

<style scoped>
.tokens-page {
  padding-top: 28px;
}
.page-head {
  align-items: flex-start;
  margin-bottom: 18px;
  gap: 16px;
}
.page-title {
  margin: 0 0 6px;
  font-size: 26px;
}
.page-sub {
  margin: 0;
  font-size: 14px;
  max-width: 720px;
  line-height: 1.6;
}
.card-title {
  margin: 0;
  font-size: 17px;
}
.usage-card {
  padding: 20px 22px;
  margin-bottom: 16px;
}
.usage-steps {
  margin: 12px 0 10px;
  padding-left: 20px;
  color: var(--text-sub);
  font-size: 14px;
  line-height: 1.9;
}
.usage-steps code {
  background: #f4f6fb;
  padding: 1px 5px;
  border-radius: 4px;
  color: var(--brand-600);
}
.code-block {
  margin: 8px 0 0;
  padding: 12px 14px;
  background: #1f2430;
  color: #e6e9f2;
  border-radius: 10px;
  font-size: 12.5px;
  line-height: 1.6;
  overflow-x: auto;
  white-space: pre-wrap;
  word-break: break-all;
}
.token-card {
  padding: 20px 22px;
}
.card-head {
  margin-bottom: 12px;
}
.table-wrap {
  overflow-x: auto;
}
.token-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
  min-width: 760px;
}
.token-table th {
  text-align: left;
  color: var(--text-sub);
  font-weight: 500;
  font-size: 13px;
  padding: 10px 12px;
  border-bottom: 1px solid var(--border-color);
  background: #fafbfe;
}
.token-table td {
  padding: 12px;
  border-bottom: 1px solid #f0f1f6;
  vertical-align: middle;
}
.token-table code {
  background: #f4f6fb;
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 12.5px;
}
.name-col {
  font-weight: 600;
}
.action-col {
  text-align: right;
  white-space: nowrap;
}
.empty-state {
  text-align: center;
  padding: 44px 0 36px;
}
.empty-emoji {
  font-size: 34px;
  margin-bottom: 8px;
}
.empty-title {
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 6px;
}
.small {
  font-size: 13px;
}
.gap-left {
  margin-left: 10px;
}
.created-warning {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 12px;
  border-radius: 10px;
  background: #fff7e6;
  color: #b45309;
  font-size: 13.5px;
  line-height: 1.6;
  margin-bottom: 12px;
}
.created-warning .el-icon {
  margin-top: 3px;
  flex: none;
}
.created-token {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  background: #f4f6fb;
  border-radius: 10px;
  margin-bottom: 12px;
}
.created-token code {
  flex: 1;
  word-break: break-all;
  font-size: 13px;
}
.created-tip {
  margin-bottom: 2px;
}
@media (max-width: 768px) {
  .page-head {
    flex-direction: column;
    align-items: stretch;
  }
  .page-title {
    font-size: 22px;
  }
}
</style>
