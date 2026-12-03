<!-- 所有桌游共用的身份、投票和结算入口，只读取当前玩家获准查看的快照。 -->
<script setup lang="ts">
import { computed, ref, watchEffect } from 'vue'
import type { Entry, Game, Room } from '../protocol'
import { useConnectionStore } from '../stores/connection'
import ActionSurface from './ActionSurface.vue'

const props = defineProps<{
  room: Room
  entry: Entry
  game: Game
  player: string
  host: boolean
}>()
const store = useConnectionStore()
const unit = computed(() => (props.entry.capabilities.missions ? '任务' : '轮'))
const notes = computed(() =>
  props.game.events.filter((e) => e.feed === 'private').reverse(),
)
const votes = computed(() =>
  props.game.events.filter((e) => e.feed === 'votes'),
)
const lastResult = computed(() =>
  props.game.events.filter((e) => e.feed === 'public' && e.round_result).at(-1),
)
const status = computed(
  () => props.game.winner || (props.game.paused ? '已暂停' : '对局中'),
)
const statusVersion = computed(
  () => props.game.winner || lastResult.value?.id || '',
)
const selectedRound = ref(props.game.round)
const activeVotes = computed(() =>
  votes.value.filter((e) => e.round === selectedRound.value),
)
// 任务牌只从已结算的公开汇总读取，组队表决仍按提案展示。
const activeQuest = computed(() =>
  props.game.mission?.history.find(
    (quest) => quest.round === selectedRound.value,
  ),
)
const latestVotes = computed(() => {
  const versions = Object.fromEntries(votes.value.map((e) => [e.round, e.id]))
  // 每项任务只结算一次。已看过组队票的玩家仍需收到任务票已公布的提醒。
  for (const quest of props.game.mission?.history ?? []) {
    versions[quest.round] = 'quest-result-' + quest.round
  }
  return versions
})

// 父组件按场次和玩家重建。会话存储只保留已读标记，身份内容以指纹比较。
const prefix = 'boardgame.read.' + props.game.session + '.' + props.player + '.'
const read = ref<Record<string, string>>({})
function isUnread(topic: string, version?: string) {
  return (
    !!version &&
    (read.value[topic] ?? sessionStorage.getItem(prefix + topic)) !== version
  )
}
function markRead(topic: string, version?: string) {
  if (!version || !isUnread(topic, version)) return
  read.value[topic] = version
  sessionStorage.setItem(prefix + topic, version)
}
const identityVersion = computed(() => {
  const g = props.game
  const content = JSON.stringify([
    g.role,
    g.role_details,
    g.team_label,
    g.team,
    notes.value[0]?.id,
  ])
  let hash = 0
  for (const c of content) hash = (Math.imul(hash, 31) + c.charCodeAt(0)) | 0
  return String(hash)
})
const unreadRounds = computed(() =>
  Object.keys(latestVotes.value)
    .map(Number)
    .filter((n) => isUnread('votes.' + n, latestVotes.value[n])),
)
const identityOpen = ref(false),
  voteOpen = ref(false),
  statusOpen = ref(false)
function openVotes() {
  // 每次打开都定位到引擎当前轮；往轮未读提醒保留在对应的轮次按钮上。
  selectedRound.value = props.game.round
  voteOpen.value = true
}
// 只有正在展示的面板和轮次计为已读，浏览旧轮次不会消掉新投票的提醒。
watchEffect(() => {
  if (identityOpen.value) markRead('identity', identityVersion.value)
  if (statusOpen.value) markRead('status', statusVersion.value)
  if (voteOpen.value)
    markRead(
      'votes.' + selectedRound.value,
      latestVotes.value[selectedRound.value],
    )
})
function name(id: string) {
  return props.room.members.find((p) => p.id === id)?.name || id
}
// 按本轮结算保存的队伍列出席位，不关联个人提交状态或牌面。
function seatName(id: string) {
  const index = props.room.members.findIndex((player) => player.id === id)
  return index >= 0
    ? `${index + 1}号 ${props.room.members[index]!.name}`
    : '未知席位'
}
function confirmRole(close: () => void) {
  const request = props.game.request
  if (request?.options.ack_role) {
    store.send('action', {
      ticket: request.ticket,
      action: 'ack_role',
      value: '',
    })
    close()
  }
}
</script>
<template>
  <ActionSurface
    v-if="entry.capabilities.hidden_roles"
    title="我的身份"
    trigger="identity"
    manual
    :unread="isUnread('identity', identityVersion)"
    @opened="identityOpen = true"
    @dismissed="identityOpen = false"
    v-slot="{ close }"
  >
    <h3>{{ entry.roles[game.role || '']?.name || game.role }}</h3>
    <p v-if="entry.capabilities.factions && game.team?.length">
      {{ game.team_label || '队友' }} · {{ game.team.map(name).join('、') }}
    </p>
    <p v-for="detail in game.role_details" :key="detail">{{ detail }}</p>
    <button
      v-if="game.request?.options.ack_role"
      class="primary"
      @click="confirmRole(close)"
    >
      确认身份
    </button>
    <details v-if="notes.length" open>
      <summary>私密消息（{{ notes.length }}）</summary>
      <div class="messages">
        <p v-for="note in notes" :key="note.id">
          <small>第 {{ note.round }} {{ unit }}</small
          ><br />
          <template v-if="note.question"
            ><strong>{{ note.question }}</strong
            ><br /></template
          >{{ note.text }}
        </p>
      </div>
    </details>
  </ActionSurface>
  <ActionSurface
    v-if="entry.capabilities.voting"
    title="公开投票历史"
    trigger="votes"
    manual
    :unread="unreadRounds.length > 0"
    @opened="openVotes"
    @dismissed="voteOpen = false"
  >
    <div class="vote-rounds" role="group" aria-label="投票轮次">
      <button
        v-for="n in game.round"
        :key="n"
        :aria-pressed="selectedRound === n"
        @click="selectedRound = n"
      >
        第 {{ n }} {{ unit
        }}<span
          v-if="unreadRounds.includes(n)"
          class="unread-mark"
          aria-label="未读"
          >!</span
        >
      </button>
    </div>
    <h3 v-if="game.mission && activeVotes.length">组队表决</h3>
    <p v-for="v in activeVotes" :key="v.id">
      <b v-if="v.proposal">提案 {{ v.proposal }} · </b>{{ v.text }}
    </p>
    <template v-if="activeQuest">
      <h3>匿名任务票 · 任务{{ activeQuest.success ? '成功' : '失败' }}</h3>
      <p>执行队员：{{ activeQuest.team.map(seatName).join('、') }}</p>
      <p>
        成功牌 {{ activeQuest.success_cards }} 张 · 失败牌
        {{ activeQuest.fail_cards }} 张
      </p>
    </template>
    <p v-if="!activeVotes.length && !activeQuest" class="muted">
      本轮暂无公开投票记录。
    </p>
  </ActionSurface>
  <ActionSurface
    :trigger="prefix + 'status.' + statusVersion"
    :manual="!statusVersion"
    remember
    :title="game.winner ? '对局结算' : '对局状态'"
    :button-label="game.winner ? status + ' · 对局结算' : status"
    :unread="isUnread('status', statusVersion)"
    @opened="statusOpen = true"
    @dismissed="statusOpen = false"
    v-slot="{ close }"
  >
    <h3>{{ status }}</h3>
    <p>
      {{
        game.result_reason ||
        '第 ' + game.round + ' ' + unit + ' · ' + game.phase
      }}
    </p>
    <template v-if="lastResult?.round_result">
      <h4>{{ lastResult.round_result.title }}</h4>
      <p>{{ lastResult.text }}</p>
      <p>{{ lastResult.round_result.detail }}</p>
    </template>
    <template v-if="game.winner">
      <p v-for="(r, p) in game.reveal" :key="p">
        {{ name(p) }} · {{ entry.roles[r]?.name || r }}
      </p>
      <button v-if="host" class="primary" @click="store.send('again')">
        再来一局
      </button>
      <button v-else @click="close()">确认结果</button>
    </template>
  </ActionSurface>
</template>
