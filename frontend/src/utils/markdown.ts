import { marked } from 'marked'
import DOMPurify from 'dompurify'

/**
 * 渲染帮助文档 Markdown：
 * - marked 解析 GFM 表格/列表/代码块；
 * - DOMPurify 过滤 HTML，防 XSS；
 * - 相对图片路径映射到 /api/v1/help/assets/...
 * - 相对 .md 链接映射到 /help/{slug}
 */
export function renderHelpMarkdown(md: string): string {
  const raw = marked.parse(md || '', { gfm: true, breaks: false, async: false }) as string
  const clean = DOMPurify.sanitize(raw, { ADD_ATTR: ['target'] })
  const tpl = document.createElement('template')
  tpl.innerHTML = clean

  tpl.content.querySelectorAll('img').forEach((img) => {
    const src = img.getAttribute('src') || ''
    if (src && !/^(https?:)?\/\//i.test(src) && !src.startsWith('/') && !src.startsWith('data:')) {
      img.setAttribute('src', '/api/v1/help/assets/' + src.replace(/^\.\//, ''))
    }
    img.setAttribute('loading', 'lazy')
    img.setAttribute('alt', img.getAttribute('alt') || '帮助配图')
  })

  tpl.content.querySelectorAll('a').forEach((a) => {
    const href = (a.getAttribute('href') || '').trim()
    if (/^https?:\/\//i.test(href)) {
      a.setAttribute('target', '_blank')
      a.setAttribute('rel', 'noopener noreferrer')
      return
    }
    if (!href || href.startsWith('#') || href.startsWith('/') || href.startsWith('mailto:')) return
    const [pathPart, hash] = href.split('#')
    if (/\.md$/i.test(pathPart)) {
      const slug = pathPart.replace(/^\.\//, '').replace(/\.md$/i, '')
      a.setAttribute('href', `/help/${slug}${hash ? '#' + hash : ''}`)
    }
  })

  return tpl.innerHTML
}

/**
 * 渲染 AI 助手消息 Markdown：
 * - marked 解析 GFM 表格/列表/代码块；
 * - DOMPurify 过滤 HTML，防 XSS；
 * - 外链新窗口打开；/help/ 链接保留（由组件拦截跳转）。
 */
export function renderAgentMarkdown(md: string): string {
  const raw = marked.parse(md || '', { gfm: true, breaks: true, async: false }) as string
  const clean = DOMPurify.sanitize(raw, { ADD_ATTR: ['target'] })
  const tpl = document.createElement('template')
  tpl.innerHTML = clean
  tpl.content.querySelectorAll('a').forEach((a) => {
    const href = (a.getAttribute('href') || '').trim()
    if (/^https?:\/\//i.test(href)) {
      a.setAttribute('target', '_blank')
      a.setAttribute('rel', 'noopener noreferrer')
    }
  })
  return tpl.innerHTML
}
