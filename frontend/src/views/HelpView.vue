<template>
  <div class="help-page">
    <header class="help-top">
      <div class="help-top-inner">
        <router-link :to="loggedIn ? '/surveys' : '/'" class="brand-link">
          <LogoBrand :size="18" />
        </router-link>
        <div class="help-top-right">
          <span class="top-badge"><el-icon><Reading /></el-icon>帮助中心</span>
          <template v-if="loggedIn">
            <el-button size="small" @click="router.push('/surveys')">返回工作台</el-button>
          </template>
          <template v-else>
            <el-button size="small" @click="router.push('/login')">登录</el-button>
            <el-button size="small" type="primary" plain @click="router.push('/register')">注册</el-button>
          </template>
        </div>
      </div>
    </header>

    <div class="help-hero">
      <h1>帮助中心</h1>
      <p class="hero-sub">了解 surveyStar 的问卷设计、考试、统计导出等功能使用方法</p>
      <div class="hero-search">
        <el-input
          v-model="keyword"
          size="large"
          placeholder="搜索帮助文档，例如：发布、考试、导出、隐藏"
          clearable
        >
          <template #prefix><el-icon><Search /></el-icon></template>
        </el-input>
      </div>
    </div>

    <main class="help-main">
      <div class="help-layout">
        <!-- 文档目录 -->
        <aside class="help-side card">
          <div class="side-title">
            <span>文档目录</span>
            <span v-if="keyword" class="muted side-count">{{ filteredDocs.length }} 篇</span>
          </div>
          <div v-if="loadingDocs" class="side-skeleton">
            <el-skeleton :rows="8" animated />
          </div>
          <div v-else-if="docsError" class="side-empty">
            <span class="muted">{{ docsError }}</span>
            <el-button size="small" text type="primary" @click="loadDocs">重试</el-button>
          </div>
          <template v-else>
            <div class="side-list">
              <router-link
                v-for="d in filteredDocs"
                :key="d.slug"
                :to="`/help/${d.slug}`"
                class="side-item"
                :class="{ active: d.slug === currentSlug }"
              >
                <span class="side-item-title">{{ d.title }}</span>
                <span class="side-item-sum">{{ d.summary }}</span>
              </router-link>
              <div v-if="!filteredDocs.length" class="side-empty muted">
                没有匹配「{{ keyword }}」的文档
              </div>
            </div>
            <div v-if="keyword" class="side-hint">
              <el-button link type="primary" size="small" @click="keyword = ''">清空搜索</el-button>
            </div>
          </template>
        </aside>

        <!-- 内容区 -->
        <section class="help-content">
          <!-- 帮助首页 -->
          <template v-if="!currentSlug">
            <div class="card welcome-card">
              <div class="welcome-icon">💡</div>
              <div>
                <h2>欢迎来到 surveyStar 帮助中心</h2>
                <p class="muted">
                  选择下方或左侧的文档查看详细说明，也可以使用搜索快速定位问题。帮助文档统一维护在项目的
                  <code>help/</code> 目录下，新增 Markdown 文档即可自动展示。
                </p>
              </div>
            </div>

            <div v-if="!loadingDocs && filteredDocs.length" class="doc-cards">
              <router-link
                v-for="d in filteredDocs"
                :key="d.slug"
                :to="`/help/${d.slug}`"
                class="doc-card card"
              >
                <div class="doc-card-head">
                  <span class="doc-card-icon"><el-icon><Document /></el-icon></span>
                  <span class="doc-card-title">{{ d.title }}</span>
                </div>
                <div class="doc-card-sum">{{ d.summary }}</div>
                <div class="doc-card-foot">
                  <div class="doc-tags">
                    <el-tag v-for="t in d.tags.slice(0, 2)" :key="t" size="small" type="info" effect="plain">
                      {{ t }}
                    </el-tag>
                  </div>
                  <span class="doc-updated">更新于 {{ d.updated }}</span>
                </div>
              </router-link>
            </div>
            <div v-else-if="loadingDocs" class="card empty-card">
              <el-skeleton :rows="5" animated />
            </div>
            <div v-else-if="!docsError" class="card empty-card muted">
              没有找到与「{{ keyword }}」相关的帮助文档，试试其他关键词。
            </div>
          </template>

          <!-- 文档详情 -->
          <template v-else>
            <div v-if="docLoading" class="card article-card">
              <el-skeleton :rows="12" animated />
            </div>
            <div v-else-if="docError" class="card state-card">
              <div class="state-icon"><el-icon :size="32"><Warning /></el-icon></div>
              <h3>{{ docError }}</h3>
              <p class="muted">请检查链接是否正确，或返回帮助中心重新选择文档。</p>
              <el-button type="primary" plain @click="router.push('/help')">返回帮助中心</el-button>
            </div>
            <template v-else-if="doc">
              <article class="card article-card">
                <div class="article-meta">
                  <div class="article-title-row">
                    <span class="article-icon"><el-icon><Document /></el-icon></span>
                    <div class="article-title-text">
                      <h1>{{ doc.title }}</h1>
                      <p v-if="doc.summary" class="article-summary">{{ doc.summary }}</p>
                    </div>
                  </div>
                  <div class="article-info">
                    <span class="muted">更新于 {{ doc.updated }}</span>
                    <el-tag v-for="t in doc.tags" :key="t" size="small" type="info" effect="plain">{{ t }}</el-tag>
                  </div>
                </div>
                <div class="markdown-body" v-html="docHtml" @click="onArticleClick"></div>
              </article>

              <div class="article-nav">
                <el-button v-if="prevDoc" plain class="nav-btn" @click="selectDoc(prevDoc.slug)">
                  <el-icon><ArrowLeft /></el-icon>
                  <span class="nav-btn-text">上一篇：{{ prevDoc.title }}</span>
                </el-button>
                <span v-else></span>
                <el-button v-if="nextDoc" plain class="nav-btn" @click="selectDoc(nextDoc.slug)">
                  <span class="nav-btn-text">下一篇：{{ nextDoc.title }}</span>
                  <el-icon><ArrowRight /></el-icon>
                </el-button>
              </div>
            </template>
          </template>
        </section>
      </div>
    </main>

    <footer class="help-footer">
      <span>surveyStar 帮助中心 · 文档持续更新中</span>
    </footer>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { helpApi } from '@/api'
import { TOKEN_KEY } from '@/api/http'
import { renderHelpMarkdown } from '@/utils/markdown'
import LogoBrand from '@/components/LogoBrand.vue'

interface HelpDocMeta {
  slug: string
  id: string
  title: string
  summary: string
  order: number
  tags: string[]
  keywords: string[]
  updated: string
}

interface HelpDoc extends HelpDocMeta {
  content: string
}

const route = useRoute()
const router = useRouter()

const loggedIn = !!localStorage.getItem(TOKEN_KEY)

const docs = ref<HelpDocMeta[]>([])
const loadingDocs = ref(true)
const docsError = ref('')
const keyword = ref('')

const doc = ref<HelpDoc | null>(null)
const docLoading = ref(false)
const docError = ref('')

const currentSlug = computed(() => String(route.params.slug || ''))

const filteredDocs = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return docs.value
  return docs.value.filter((d) => {
    const haystack = [d.title, d.summary, d.slug, ...(d.tags || []), ...(d.keywords || [])]
      .join(' ')
      .toLowerCase()
    return haystack.includes(kw)
  })
})

const docHtml = computed(() => (doc.value ? renderHelpMarkdown(doc.value.content) : ''))

const currentIndex = computed(() => docs.value.findIndex((d) => d.slug === currentSlug.value))
const prevDoc = computed(() => (currentIndex.value > 0 ? docs.value[currentIndex.value - 1] : null))
const nextDoc = computed(() =>
  currentIndex.value >= 0 && currentIndex.value < docs.value.length - 1
    ? docs.value[currentIndex.value + 1]
    : null,
)

async function loadDocs() {
  loadingDocs.value = true
  docsError.value = ''
  try {
    const data = await helpApi.list()
    docs.value = data.items || []
  } catch (e: any) {
    docsError.value = e.message || '加载帮助文档列表失败'
  } finally {
    loadingDocs.value = false
  }
}

async function loadDoc(slug: string) {
  if (!slug) {
    doc.value = null
    docError.value = ''
    document.title = '帮助中心 - surveyStar'
    return
  }
  docLoading.value = true
  docError.value = ''
  doc.value = null
  try {
    const data: HelpDoc = await helpApi.get(slug)
    doc.value = data
    document.title = `${data.title} - surveyStar 帮助中心`
  } catch (e: any) {
    docError.value = e.message || '帮助文档不存在'
    document.title = '帮助中心 - surveyStar'
  } finally {
    docLoading.value = false
  }
}

function selectDoc(slug: string) {
  router.push(`/help/${slug}`)
}

watch(
  currentSlug,
  (slug) => {
    loadDoc(slug)
    if (slug) window.scrollTo({ top: 0, behavior: 'smooth' })
  },
  { immediate: true },
)

onMounted(loadDocs)

function onArticleClick(e: MouseEvent) {
  const target = (e.target as HTMLElement).closest('a')
  if (!target) return
  const href = target.getAttribute('href') || ''
  if (href.startsWith('/help/')) {
    e.preventDefault()
    router.push(href)
  }
}
</script>

<style scoped>
.help-page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: linear-gradient(180deg, #edefff 0%, #f4f6fb 300px, #f4f6fb 100%);
}
.help-top {
  background: rgba(255, 255, 255, 0.85);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid rgba(230, 232, 240, 0.9);
}
.help-top-inner {
  max-width: 1200px;
  margin: 0 auto;
  padding: 0 20px;
  height: 60px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.brand-link {
  display: inline-flex;
  align-items: center;
}
.help-top-right {
  display: flex;
  align-items: center;
  gap: 8px;
}
.top-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 13px;
  color: var(--brand-600);
  background: var(--brand-100);
  padding: 5px 11px;
  border-radius: 999px;
  font-weight: 600;
}
.help-hero {
  max-width: 1200px;
  width: 100%;
  margin: 0 auto;
  padding: 30px 20px 8px;
  text-align: center;
}
.help-hero h1 {
  margin: 0 0 8px;
  font-size: 30px;
  letter-spacing: -0.3px;
}
.hero-sub {
  margin: 0 0 18px;
  color: var(--text-sub);
  font-size: 15px;
}
.hero-search {
  max-width: 520px;
  margin: 0 auto;
}
.hero-search :deep(.el-input__wrapper) {
  border-radius: 999px;
  padding-left: 16px;
  box-shadow: 0 4px 16px rgba(84, 82, 214, 0.1), 0 0 0 1px #dde0f5 inset;
}
.help-main {
  flex: 1;
  width: 100%;
  max-width: 1200px;
  margin: 0 auto;
  padding: 20px 20px 36px;
}
.help-layout {
  display: grid;
  grid-template-columns: 270px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}
.help-side {
  padding: 16px 12px;
  position: sticky;
  top: 76px;
  max-height: calc(100vh - 100px);
  overflow-y: auto;
}
.side-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 8px 10px;
  font-size: 15px;
  font-weight: 700;
}
.side-count {
  font-size: 12px;
  font-weight: 400;
}
.side-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.side-item {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 9px 10px;
  border-radius: 10px;
  color: var(--text-main);
  transition: all 0.15s;
  border: 1px solid transparent;
}
.side-item:hover {
  background: var(--brand-50);
  color: var(--brand-600);
}
.side-item.active {
  background: var(--brand-100);
  border-color: #d6d9fb;
  color: var(--brand-600);
}
.side-item-title {
  font-size: 14px;
  font-weight: 600;
  line-height: 1.45;
}
.side-item-sum {
  font-size: 12px;
  color: var(--text-sub);
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.side-item.active .side-item-sum {
  color: #6d6fb5;
}
.side-empty {
  padding: 16px 8px;
  font-size: 13px;
  text-align: center;
}
.side-hint {
  padding: 10px 8px 2px;
  text-align: center;
}
.help-content {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.welcome-card {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  padding: 20px 22px;
}
.welcome-icon {
  font-size: 30px;
  line-height: 1.2;
  flex: none;
}
.welcome-card h2 {
  margin: 0 0 6px;
  font-size: 18px;
}
.welcome-card p {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.75;
}
.welcome-card code {
  background: #eef0ff;
  color: var(--brand-600);
  padding: 1px 6px;
  border-radius: 5px;
  font-size: 12.5px;
}
.doc-cards {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}
.doc-card {
  display: flex;
  flex-direction: column;
  padding: 16px 18px;
  transition: all 0.18s;
  color: var(--text-main);
}
.doc-card:hover {
  border-color: #c7cbf5;
  box-shadow: 0 8px 22px rgba(84, 82, 214, 0.12);
  transform: translateY(-2px);
}
.doc-card-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.doc-card-icon {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  background: var(--brand-100);
  color: var(--brand-600);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
  font-size: 15px;
}
.doc-card-title {
  font-size: 15.5px;
  font-weight: 700;
}
.doc-card-sum {
  font-size: 13px;
  color: var(--text-sub);
  line-height: 1.65;
  flex: 1;
  margin-bottom: 12px;
}
.doc-card-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.doc-tags {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
}
.doc-updated {
  font-size: 12px;
  color: #98a2b3;
  white-space: nowrap;
}
.empty-card {
  padding: 36px 20px;
  text-align: center;
  font-size: 14px;
}
.article-card {
  padding: 26px 30px 30px;
}
.article-meta {
  padding-bottom: 16px;
  margin-bottom: 18px;
  border-bottom: 1px solid #eef0f6;
}
.article-title-row {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 10px;
}
.article-icon {
  flex: none;
  width: 40px;
  height: 40px;
  border-radius: 11px;
  background: linear-gradient(135deg, #5452d6, #7c3aed);
  color: #fff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 19px;
  box-shadow: 0 5px 14px rgba(84, 82, 214, 0.25);
}
.article-title-text {
  min-width: 0;
}
.article-title-text h1 {
  margin: 0 0 5px;
  font-size: 23px;
  line-height: 1.4;
  word-break: break-word;
}
.article-summary {
  margin: 0;
  font-size: 13.5px;
  color: var(--text-sub);
  line-height: 1.6;
}
.article-info {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 12px;
}
.article-nav {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}
.nav-btn {
  max-width: 48%;
}
.nav-btn-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.state-card {
  padding: 48px 24px;
  text-align: center;
}
.state-icon {
  width: 64px;
  height: 64px;
  border-radius: 50%;
  background: #fff4e5;
  color: #d97706;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 12px;
}
.state-card h3 {
  margin: 0 0 8px;
  font-size: 18px;
}
.state-card p {
  margin: 0 0 18px;
  font-size: 13.5px;
}

/* Markdown 正文样式 */
.markdown-body {
  font-size: 15px;
  line-height: 1.85;
  color: #333a48;
  word-break: break-word;
}
.markdown-body :deep(h1) {
  font-size: 24px;
  margin: 4px 0 16px;
  color: var(--text-main);
  line-height: 1.4;
}
/* 文章头部已展示 frontmatter 标题，隐藏正文开头的同名一级标题避免重复 */
.markdown-body :deep(> h1:first-child) {
  display: none;
}
.markdown-body :deep(h2) {
  font-size: 19px;
  margin: 28px 0 12px;
  padding-bottom: 8px;
  border-bottom: 1px solid #eef0f6;
  color: var(--text-main);
  line-height: 1.45;
}
.markdown-body :deep(h3) {
  font-size: 16.5px;
  margin: 20px 0 8px;
  color: var(--text-main);
}
.markdown-body :deep(h4) {
  font-size: 15px;
  margin: 16px 0 6px;
}
.markdown-body :deep(p) {
  margin: 10px 0;
}
.markdown-body :deep(ul),
.markdown-body :deep(ol) {
  margin: 10px 0;
  padding-left: 24px;
}
.markdown-body :deep(li) {
  margin: 4px 0;
}
.markdown-body :deep(li > p) {
  margin: 4px 0;
}
.markdown-body :deep(strong) {
  color: #1f2430;
  font-weight: 700;
}
.markdown-body :deep(a) {
  color: var(--brand-600);
  font-weight: 500;
  text-decoration: underline;
  text-underline-offset: 3px;
}
.markdown-body :deep(a:hover) {
  color: #4338ca;
}
.markdown-body :deep(img) {
  display: block;
  max-width: 100%;
  height: auto;
  margin: 14px auto;
  border-radius: 12px;
  border: 1px solid #e9ebf5;
  box-shadow: 0 4px 14px rgba(31, 36, 48, 0.06);
}
.markdown-body :deep(blockquote) {
  margin: 14px 0;
  padding: 10px 14px;
  border-left: 4px solid #a5aaf0;
  background: #f7f8ff;
  border-radius: 0 10px 10px 0;
  color: #4b5565;
}
.markdown-body :deep(blockquote p) {
  margin: 4px 0;
}
.markdown-body :deep(code) {
  font-family: Consolas, 'Courier New', monospace;
  font-size: 13px;
  background: #f1f3f9;
  color: #c7254e;
  padding: 2px 6px;
  border-radius: 5px;
}
.markdown-body :deep(pre) {
  background: #1f2430;
  color: #e6e9f2;
  padding: 14px 16px;
  border-radius: 12px;
  overflow-x: auto;
  margin: 14px 0;
}
.markdown-body :deep(pre code) {
  background: transparent;
  color: inherit;
  padding: 0;
  font-size: 13px;
}
.markdown-body :deep(table) {
  width: 100%;
  border-collapse: collapse;
  margin: 14px 0;
  font-size: 13.5px;
  display: block;
  overflow-x: auto;
  white-space: normal;
}
.markdown-body :deep(th),
.markdown-body :deep(td) {
  border: 1px solid #e4e7f0;
  padding: 8px 10px;
  text-align: left;
  vertical-align: top;
  line-height: 1.65;
}
.markdown-body :deep(th) {
  background: #f6f7fd;
  color: #3f4658;
  font-weight: 600;
  white-space: nowrap;
}
.markdown-body :deep(tr:nth-child(even) td) {
  background: #fbfcff;
}
.markdown-body :deep(hr) {
  border: none;
  border-top: 1px dashed #dfe3ee;
  margin: 22px 0;
}
.help-footer {
  text-align: center;
  font-size: 12px;
  color: var(--text-sub);
  padding: 16px 12px 26px;
}

@media (max-width: 900px) {
  .help-layout {
    grid-template-columns: 1fr;
  }
  .help-side {
    position: static;
    max-height: none;
    padding: 12px 10px;
  }
  .side-title {
    padding-bottom: 8px;
  }
  .side-list {
    flex-direction: row;
    overflow-x: auto;
    gap: 8px;
    padding-bottom: 4px;
  }
  .side-item {
    flex: none;
    max-width: 190px;
    min-width: 130px;
    border-color: #e8eaf5;
    background: #fbfcff;
  }
  .side-item-sum {
    display: none;
  }
  .doc-cards {
    grid-template-columns: 1fr;
  }
  .article-card {
    padding: 18px 14px 22px;
  }
  .article-title-text h1 {
    font-size: 20px;
  }
  .help-hero {
    padding: 22px 14px 4px;
  }
  .help-hero h1 {
    font-size: 25px;
  }
  .hero-sub {
    font-size: 13.5px;
  }
  .help-main {
    padding: 14px 12px 28px;
  }
  .help-top-inner {
    padding: 0 12px;
  }
  .top-badge {
    display: none;
  }
  .nav-btn {
    max-width: 100%;
  }
  .article-nav {
    flex-direction: column;
  }
}
</style>
