<!-- 将同一组操作按请求呈现为普通面板或原生模态框；可收起并重新打开。 -->
<script setup lang="ts">
import { ref, watch, nextTick } from 'vue'
import DialogTitle from './DialogTitle.vue'
const props = defineProps<{
  title: string
  trigger: string
  hint?: string
  remember?: boolean
  manual?: boolean
  buttonLabel?: string
  unread?: boolean
}>()
const emit = defineEmits<{ opened: []; dismissed: [] }>()
const dialog = ref<HTMLDialogElement | null>(null)
function open() {
  if (!dialog.value || dialog.value.open) return
  dialog.value.showModal()
  emit('opened')
}
function dismiss() {
  emit('dismissed')
  if (props.remember)
    sessionStorage.setItem('boardgame.notice.' + props.trigger, '1')
}
function close() {
  dialog.value?.close()
}
watch(
  () => props.trigger,
  async (key) => {
    await nextTick()
    if (
      props.manual ||
      (props.remember && sessionStorage.getItem('boardgame.notice.' + key))
    )
      return
    if (key && props.trigger === key && dialog.value && !dialog.value.open)
      open()
  },
  { immediate: true, flush: 'post' },
)
</script>
<template>
  <div v-if="!trigger"><slot :close="close" /></div>
  <template v-else>
    <button type="button" aria-haspopup="dialog" @click="open">
      {{ buttonLabel || title }}
      <span v-if="unread" class="unread-mark" aria-label="有待查看信息">!</span>
    </button>
    <dialog
      ref="dialog"
      class="action-dialog"
      :aria-label="title"
      @close="dismiss"
    >
      <header class="list-row">
        <DialogTitle>{{ title }}</DialogTitle>
        <button aria-label="收起弹窗" @click="dialog?.close()">收起</button>
      </header>
      <p v-if="hint" class="muted">{{ hint }}</p>
      <slot :close="close" />
    </dialog>
  </template>
</template>
