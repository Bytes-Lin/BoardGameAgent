<!-- 将同一组操作按请求呈现为普通面板或原生模态框；可收起并重新打开。 -->
<script setup lang="ts">
import { ref, watch, nextTick } from 'vue'
import DialogTitle from './DialogTitle.vue'
const props = defineProps<{
  title: string
  trigger: string
  hint?: string
  remember?: boolean
}>()
const dialog = ref<HTMLDialogElement | null>(null)
function dismiss() {
  if (props.remember)
    sessionStorage.setItem('boardgame.notice.' + props.trigger, '1')
}
watch(
  () => props.trigger,
  async (key) => {
    await nextTick()
    if (props.remember && sessionStorage.getItem('boardgame.notice.' + key))
      return
    if (key && props.trigger === key && dialog.value && !dialog.value.open)
      dialog.value.showModal()
  },
  { immediate: true, flush: 'post' },
)
</script>
<template>
  <div v-if="!trigger"><slot /></div>
  <template v-else>
    <button @click="dialog?.showModal()">{{ title }}</button>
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
      <slot />
    </dialog>
  </template>
</template>
