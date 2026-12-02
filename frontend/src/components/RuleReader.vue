<!-- 只请求服务端注册的章节，Markdown 经消毒后呈现，切换时取消旧请求。 -->
<script setup lang="ts">
import { ref, watch } from 'vue'
import { BookOpen, X } from 'lucide-vue-next'
import MarkdownIt from 'markdown-it'
import DOMPurify from 'dompurify'
import type { Entry } from '../protocol'
import DialogTitle from './DialogTitle.vue'
const props = defineProps<{ entry: Entry }>()
const doc = ref(
  props.entry.documents.includes('rules') ? 'rules' : props.entry.documents[0],
)
const open = ref(false)
const dialog = ref<HTMLDialogElement | null>(null)
const article = ref<HTMLElement | null>(null)
const loading = ref(false)
const html = ref('')
const md = new MarkdownIt({ html: false, linkify: false })
const names: Record<string, string> = {
  introduction: '游戏简介',
  rules: '完整规则',
  boards: '游戏版型',
  game_flow: '游戏流程',
  voting: '投票规则',
  victory_conditions: '胜利条件',
  skills: '技能结算',
  terms: '常用术语',
}
// 原生弹窗管理键盘焦点和 Escape，只有打开并选定章节时才请求正文。
function showRules() {
  dialog.value?.showModal()
  open.value = true
}
watch([doc, open, () => props.entry], async (_, __, cleanup) => {
  if (!open.value || !doc.value) return
  loading.value = true
  html.value = ''
  article.value?.scrollTo(0, 0)
  const request = new AbortController()
  cleanup(() => request.abort())
  try {
    const res = await fetch(
      '/api/games/' +
        encodeURIComponent(props.entry.id) +
        '/rules/' +
        encodeURIComponent(doc.value),
      { signal: request.signal },
    )
    if (!res.ok) throw Error()
    const data = await res.json()
    if (!request.signal.aborted)
      html.value = DOMPurify.sanitize(md.render(data.markdown), {
        FORBID_TAGS: ['a', 'img'],
      })
  } catch {
    if (!request.signal.aborted) html.value = '规则暂时无法读取。'
  } finally {
    if (!request.signal.aborted) loading.value = false
  }
})
</script>
<template>
  <button
    class="with-icon"
    type="button"
    aria-haspopup="dialog"
    @click="showRules"
  >
    <BookOpen :size="17" aria-hidden="true" />游戏规则
  </button>
  <dialog
    ref="dialog"
    class="action-dialog rules-dialog"
    aria-labelledby="rules-title"
    @close="open = false"
  >
    <header class="dialog-heading">
      <DialogTitle id="rules-title">
        {{ entry.name }}规则 <small>v{{ entry.version }}</small>
      </DialogTitle>
      <button
        class="icon-button"
        type="button"
        aria-label="关闭规则"
        @click="dialog?.close()"
      >
        <X :size="18" aria-hidden="true" />
      </button>
    </header>
    <label class="rules-chapter"
      >章节<select v-model="doc">
        <option v-for="id in entry.documents" :key="id" :value="id">
          {{ names[id] || entry.roles[id.replace('role_', '')]?.name || id }}
        </option>
      </select></label
    >
    <p v-if="loading" role="status">正在读取规则…</p>
    <article
      ref="article"
      class="rule-copy"
      tabindex="0"
      aria-label="规则正文"
      v-html="html"
    ></article>
  </dialog>
</template>
