<!-- 通用行动面板只渲染本人的合法请求；狼队会议按阶段隔离，聊天和正式选票分开。 -->
<script setup lang="ts">
import { computed, ref, watch, onMounted, onUnmounted } from 'vue'
import type { Game, Room } from '../protocol'
import { useConnectionStore } from '../stores/connection'
import ActionSurface from './ActionSurface.vue'
const props = defineProps<{ game: Game; room: Room }>()
const store = useConnectionStore()
const request = computed(() => props.game.request)
const now = ref(Date.now())
let timer: number
onMounted(() => {
  timer = window.setInterval(() => {
    now.value = Date.now()
  }, 500)
})
onUnmounted(() => window.clearInterval(timer))
const seconds = computed(() => {
  if (props.game.remaining !== undefined) return Math.ceil(props.game.remaining)
  const deadline = request.value?.deadline ?? props.game.deadline
  return deadline === undefined
    ? null
    : Math.max(0, Math.ceil(deadline - now.value / 1000))
})
const names: Record<string, string> = {
  speak: '发送发言',
  channel: '发送阵营消息',
  finish: '发言完毕',
  skip: '跳过发言',
  reopen: '撤销完成',
  vote: '提交选票',
  guard: '守护',
  inspect: '查验',
  pass: '放弃行动',
  save: '使用解药',
  poison: '使用毒药',
  shoot: '开枪',
}
const phases: Record<string, string> = {
  guard: '守卫行动',
  witch: '女巫行动',
  seer: '预言家行动',
  hunter: '猎人反应',
  wolf_discuss: '狼队首轮讨论',
  wolf_discuss_2: '狼队末轮讨论',
  wolf_vote: '狼队首轮投票',
  wolf_vote_2: '狼队末轮投票',
}
const privatePhase = computed(
  () =>
    props.game.meeting ||
    (request.value && phases[request.value.phase] ? request.value.phase : ''),
)
const dialogKey = computed(() => {
  if (props.game.meeting)
    return props.game.session + ':' + props.game.day + ':' + props.game.meeting
  return privatePhase.value || request.value?.options.vote
    ? request.value?.ticket || ''
    : ''
})
// 狼队在讨论里确认的是进入投票，正式选票在下一阶段单独提交。
const wolfDiscussion = computed(() =>
  props.game.meeting?.startsWith('wolf_discuss'),
)
// 狼队确认按钮单独放在聊天输入区下方，收起、暂停或重连后以服务端状态为准。
const visibleOptions = computed(() => {
  const options = request.value?.options ?? {}
  if (!wolfDiscussion.value) return options
  const { finish, reopen, ...others } = options
  return others
})
const canFinish = computed(
  () => request.value?.options.finish?.includes('') === true,
)
const canReopen = computed(
  () => request.value?.options.reopen?.includes('') === true,
)
const content = ref('')
const selections = ref<Record<string, string>>({})
watch(
  [() => request.value?.ticket, () => props.game.meeting],
  () => {
    selections.value = {}
    content.value = ''
  },
  { immediate: true },
)
function label(id: string) {
  const index = props.room.members.findIndex((m) => m.id === id)
  return index < 0
    ? { PASS: '空刀', ABSTAIN: '弃权' }[id] || id
    : index + 1 + '号 · ' + props.room.members[index]!.name
}
function submit(op: string, value: string) {
  if (!request.value) return
  if (op === 'channel' && value === '发言完毕' && canFinish.value)
    store.send('action', {
      ticket: request.value.ticket,
      action: 'finish',
      value: '',
    })
  else store.send('action', { ticket: request.value.ticket, action: op, value })
  if (op === 'speak' || op === 'channel') content.value = ''
}
</script>
<template>
  <section class="surface action-box">
    <div class="list-row">
      <h2>{{ privatePhase ? phases[privatePhase] : game.phase }}</h2>
      <span v-if="seconds !== null" class="clock">{{ seconds }} 秒</span>
    </div>
    <p v-if="game.paused" role="status">游戏已暂停</p>
    <p v-if="game.finished_count !== undefined">
      发言完毕 {{ game.finished_count }} / {{ game.alive.length }}
    </p>
    <ActionSurface
      :trigger="dialogKey"
      :title="phases[privatePhase] || game.phase"
      :hint="
        seconds === null
          ? ''
          : (game.paused ? '已暂停 · ' : '剩余 ') + seconds + ' 秒'
      "
    >
      <div v-if="game.meeting" class="messages faction">
        <p
          v-for="e in game.events.filter(
            (e) =>
              e.day === game.day && ['faction', 'wolf_votes'].includes(e.kind),
          )"
          :key="e.id"
        >
          <b v-if="e.speaker">{{ label(e.speaker) }} · </b>{{ e.text }}
        </p>
      </div>
      <div v-for="(choices, op) in visibleOptions" :key="op" class="act">
        <template v-if="choices === null">
          <textarea
            v-model="content"
            rows="2"
            maxlength="150"
            :placeholder="op === 'channel' ? '仅当前阵营可见' : '公开游戏发言'"
          />
          <button
            class="primary"
            :disabled="!content.trim()"
            @click="submit(op, content.trim())"
          >
            {{ names[op] || op }}
          </button>
        </template>
        <button
          v-else-if="choices.length === 1 && choices[0] === ''"
          @click="submit(op, '')"
        >
          {{ names[op] || op }}
        </button>
        <template v-else-if="choices.length"
          ><select v-model="selections[op]" :aria-label="names[op]">
            <option disabled value="">选择目标</option>
            <option v-for="id in choices" :key="id" :value="id">
              {{ label(id) }}
            </option>
          </select>
          <button
            :disabled="!choices.includes(selections[op] || '')"
            @click="submit(op, selections[op]!)"
          >
            {{ names[op] || op }}
          </button></template
        >
      </div>
      <footer v-if="wolfDiscussion" class="wolf-discussion-footer">
        <p v-if="game.pending_wolf_speakers" class="muted" role="status">
          待确认：{{
            game.pending_wolf_speakers.map(label).join('、')
          }}。全员发言完毕后立即投票。
        </p>
        <button v-if="canReopen" type="button" @click="submit('reopen', '')">
          撤销发言完毕，继续讨论
        </button>
        <button
          v-else
          class="primary"
          type="button"
          :disabled="!canFinish"
          @click="submit('finish', '')"
        >
          发言完毕
        </button>
        <p
          v-if="request && !canFinish && !canReopen && !game.paused"
          class="muted"
          role="status"
        >
          当前后端未提供发言确认操作，请在本局结束后重启后端并刷新页面。
        </p>
      </footer>
      <p v-if="game.own_vote">你的选票 · {{ label(game.own_vote) }}</p>
      <p v-else-if="!request && !game.winner && !game.paused" class="muted">
        等待其他玩家行动
      </p>
    </ActionSurface>
  </section>
</template>
