<!-- 所有弹窗共用标题拖拽手柄，按钮、输入框和正文滚动独立处理。 -->
<script setup lang="ts">
import { computed, ref } from 'vue'
import { useEventListener, useResizeObserver } from '@vueuse/core'
import { GripHorizontal } from 'lucide-vue-next'

const title = ref<HTMLElement | null>(null)
const dialog = computed(() => title.value?.closest('dialog'))
let drag: { id: number; x: number; y: number } | null = null

function begin(event: PointerEvent) {
  const box = dialog.value?.getBoundingClientRect()
  if (!box || !event.isPrimary || event.button !== 0) return
  drag = {
    id: event.pointerId,
    x: event.clientX - box.left,
    y: event.clientY - box.top,
  }
  title.value?.setPointerCapture(event.pointerId)
}

// 每次移动和尺寸变化都把弹窗限制在可见区域内。
function place(left: number, top: number) {
  const panel = dialog.value
  if (!panel?.open) return
  const box = panel.getBoundingClientRect()
  const viewport = document.documentElement
  panel.classList.add('positioned-dialog')
  panel.style.left =
    Math.max(0, Math.min(left, viewport.clientWidth - box.width)) + 'px'
  panel.style.top =
    Math.max(0, Math.min(top, viewport.clientHeight - box.height)) + 'px'
}
function move(event: PointerEvent) {
  if (drag?.id === event.pointerId)
    place(event.clientX - drag.x, event.clientY - drag.y)
}
function constrain() {
  if (!dialog.value?.classList.contains('positioned-dialog')) return
  const box = dialog.value.getBoundingClientRect()
  place(box.left, box.top)
}
useEventListener(window, 'resize', constrain)
useResizeObserver(dialog, constrain)
useEventListener(dialog, 'close', () => {
  drag = null
  const panel = dialog.value
  if (!panel) return
  panel.classList.remove('positioned-dialog')
  panel.style.removeProperty('left')
  panel.style.removeProperty('top')
})
</script>
<template>
  <h2
    ref="title"
    class="dialog-handle"
    title="拖动标题移动弹窗"
    @pointerdown="begin"
    @pointermove="move"
    @lostpointercapture="drag = null"
  >
    <GripHorizontal :size="18" aria-hidden="true" /><slot />
  </h2>
</template>
