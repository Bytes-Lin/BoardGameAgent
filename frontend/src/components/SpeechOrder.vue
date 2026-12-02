<!-- 按公开快照展示当前轮次，开局前仅预览已加入的座位。 -->
<script setup lang="ts">
import { computed } from 'vue'
import type { Room } from '../protocol'

const props = defineProps<{ room: Room }>()
const game = computed(() => props.room.game)
const seats = computed(
  () =>
    new Map(
      props.room.members.map(
        (member, index) =>
          [member.id, { name: member.name, number: index + 1 }] as const,
      ),
    ),
)
const order = computed(() =>
  game.value ? (game.value.speech_order ?? []) : [...seats.value.keys()],
)
const current = computed(() => order.value.indexOf(game.value?.speaker ?? ''))

// 超时和主动跳过都会推进队列，因此用“已轮过”标记经过的座位。
function status(index: number) {
  if (!game.value) return ''
  if (index === current.value)
    return game.value.paused ? '当前 · 已暂停' : '正在发言'
  return index < current.value ? '已轮过' : '待发言'
}
</script>
<template>
  <section class="surface speech-panel" aria-labelledby="speech-title">
    <h2 id="speech-title">发言顺序</h2>
    <p class="muted">
      {{ !game ? '开局前座次' : game.winner ? '对局已结束' : game.phase }}
    </p>
    <ol v-if="order.length" class="speech-route">
      <li
        v-for="(id, index) in order"
        :key="id"
        :aria-current="index === current ? 'step' : undefined"
      >
        <span
          class="route-seat"
          :aria-label="seats.get(id)?.number + ' 号座位'"
          >{{ seats.get(id)?.number }}</span
        >
        <div>
          <strong>{{ seats.get(id)?.name }}</strong
          ><small v-if="game">{{ status(index) }}</small>
        </div>
      </li>
    </ol>
    <p v-else-if="game && !game.winner" class="muted">当前没有顺序发言。</p>
  </section>
</template>
