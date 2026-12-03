<!-- 依据服务端的授权请求呈现文本、单选或定额座位操作，讨论与投票分开。 -->
<script setup lang="ts">
import { computed, ref, watch, onMounted, onUnmounted } from 'vue'
import type { Game, Room } from '../protocol'
import { useConnectionStore } from '../stores/connection'
import ActionSurface from './ActionSurface.vue'
import SeatSelection from './SeatSelection.vue'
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
const names = computed<Record<string, string>>(() => ({
  speak: '发送发言',
  channel: '发送阵营消息',
  finish: '发言完毕',
  skip: '跳过发言',
  reopen: '撤销完成',
  vote: '提交选票',
  ...request.value?.labels,
}))
const privateTitle = computed(
  () => props.game.meeting_title || request.value?.dialog_title,
)
const dialogKey = computed(() => {
  if (props.game.meeting)
    return (
      props.game.session + ':' + props.game.round + ':' + props.game.meeting
    )
  return privateTitle.value || request.value?.options.vote
    ? request.value?.ticket || ''
    : ''
})
// 只有收到待确认名单的参与者才会看到讨论确认区。
const discussion = computed(() => props.game.pending_speakers !== undefined)
const visibleOptions = computed(() => {
  const options = request.value?.options ?? {}
  if (!discussion.value) return options
  const { finish, reopen, ...others } = options
  return others
})
function canConfirm(op: string) {
  const choices = request.value?.options[op]
  return Array.isArray(choices) && choices.includes('')
}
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
    ? props.game.choice_labels?.[id] || id
    : index + 1 + '号 · ' + props.room.members[index]!.name
}
function submit(op: string, value: string | string[]) {
  if (!request.value) return
  store.send('action', { ticket: request.value.ticket, action: op, value })
  if (op === 'speak' || op === 'channel') content.value = ''
}
</script>
<template>
  <section class="surface action-box">
    <div class="list-row">
      <h2>{{ privateTitle || game.phase }}</h2>
      <span v-if="seconds !== null" class="clock">{{ seconds }} 秒</span>
    </div>
    <p v-if="game.paused" role="status">游戏已暂停</p>
    <p
      v-if="
        game.finished_count !== undefined && game.speaker_count !== undefined
      "
    >
      发言完毕 {{ game.finished_count }} / {{ game.speaker_count }}
    </p>
    <ActionSurface
      :trigger="dialogKey"
      :title="privateTitle || game.phase"
      :hint="
        seconds === null
          ? ''
          : (game.paused ? '已暂停 · ' : '剩余 ') + seconds + ' 秒'
      "
    >
      <p
        v-if="
          game.mission &&
          (request?.options.vote ||
            request?.options.propose_team ||
            request?.options.quest_card)
        "
      >
        任务 {{ game.round }} · 提案 {{ game.mission.proposal }} · 连续否决
        {{ game.mission.rejections }} 次
        <template v-if="game.mission.team.length"
          ><br />队伍 · {{ game.mission.team.map(label).join('、') }}</template
        >
        <br />本任务达到
        {{ game.mission.thresholds[game.round - 1] }} 张失败牌即失败
      </p>
      <p v-if="game.mission?.submitted !== undefined">
        已表决 {{ game.mission.submitted }} / {{ room.capacity }}
      </p>
      <p v-if="game.meeting && game.mission && game.team">
        {{ game.team_label }} · {{ game.team.map(label).join('、') }}
      </p>
      <div v-if="game.meeting" class="messages faction">
        <p
          v-for="e in game.events.filter(
            (e) => e.round === game.round && e.feed === 'channel',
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
        <SeatSelection
          v-else-if="!Array.isArray(choices)"
          :key="request?.ticket"
          :candidates="choices.candidates"
          :count="choices.count"
          :title="names[op] || op"
          :label="label"
          @submit="submit(op, $event)"
        />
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
      <footer v-if="discussion" class="discussion-footer">
        <p v-if="game.pending_speakers" class="muted" role="status">
          待确认：{{ game.pending_speakers.map(label).join('、') }}。{{
            game.finish_hint
          }}
        </p>
        <button
          v-if="canConfirm('reopen')"
          type="button"
          @click="submit('reopen', '')"
        >
          撤销发言完毕，继续讨论
        </button>
        <button
          v-else
          class="primary"
          type="button"
          :disabled="!canConfirm('finish')"
          @click="submit('finish', '')"
        >
          发言完毕
        </button>
        <p
          v-if="
            request &&
            !canConfirm('finish') &&
            !canConfirm('reopen') &&
            !game.paused
          "
          class="muted"
          role="status"
        >
          当前后端未提供发言确认操作，请在本局结束后重启后端并刷新页面。
        </p>
      </footer>
      <p v-if="game.own_vote">你的选择 · {{ label(game.own_vote) }}</p>
      <p v-else-if="!request && !game.winner && !game.paused" class="muted">
        等待其他玩家行动
      </p>
    </ActionSurface>
  </section>
</template>
