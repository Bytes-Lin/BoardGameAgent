<!-- 房间共用座位、聊天、身份卡和行动组件，界面仅展示服务端给本人的字段。 -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { CircleX } from 'lucide-vue-next'
import type { Entry, Room } from '../protocol'
import { useConnectionStore } from '../stores/connection'
import GameActions from '../components/GameActions.vue'
import RuleReader from '../components/RuleReader.vue'
import SpeechOrder from '../components/SpeechOrder.vue'
import { avatarUrl } from '../avatars'
import ActionSurface from '../components/ActionSurface.vue'

const props = defineProps<{ room: Room; entry: Entry }>()
const store = useConnectionStore()
const me = computed(() =>
  props.room.members.find((m) => m.id === store.state?.me),
)
const host = computed(() => props.room.host === me.value?.id)
const game = computed(() => props.room.game)
// 立即提交单项变更，以下发的房间值显示结果，校验失败时仍显示已生效的选项。
function changeSetting(field: 'board' | 'mode', event: Event) {
  const select = event.target as HTMLSelectElement
  const value = select.value
  select.value = String(props.room[field])
  store.send('config', { [field]: field === 'mode' ? Number(value) : value })
}
const personality = ref('稳健'),
  botName = ref(''),
  successor = ref(''),
  social = ref(''),
  question = ref('')
const traitLabels = [
  '攻击性',
  '策略欺骗倾向',
  '发言积极性',
  '风险偏好',
  '合作意愿',
  '理性程度',
]
const traits = ref<Record<string, number>>(
  Object.fromEntries(traitLabels.map((label) => [label, 3])),
)
// 切回预设后只发送当前选中的人格，自定义草稿可留待下次使用。
function addPlayer() {
  store.send('add_ai', {
    value: botName.value,
    personality: personality.value,
    traits: personality.value === '自定义' ? traits.value : {},
  })
}
const acknowledged = ref(false),
  round = ref(0)
const roleTitle = computed(
  () => props.entry.roles[game.value?.role || '']?.name || '',
)
const privateNotes = computed(
  () =>
    game.value?.events.filter((e) =>
      ['inspection', 'private', 'eliminated', 'gm_answer'].includes(e.kind),
    ) || [],
)
const history = computed(
  () =>
    game.value?.events.filter(
      (e) =>
        ![
          'faction',
          'wolf_votes',
          'inspection',
          'private',
          'eliminated',
          'gm_answer',
          'votes',
        ].includes(e.kind) && e.day === (round.value || game.value?.day),
    ) || [],
)
const elimination = computed(() =>
  privateNotes.value.find((e) => e.kind === 'eliminated'),
)
const votes = computed(
  () => game.value?.events.filter((e) => e.kind === 'votes') || [],
)
function name(id: string) {
  return props.room.members.find((p) => p.id === id)?.name || id
}
function role(id: string) {
  return props.entry.roles[id]?.name || id
}
watch(
  () => game.value?.session,
  () => {
    round.value = 0
    acknowledged.value = false
  },
  { immediate: true },
)
const targetMembers = computed(() =>
  props.room.members.filter(
    (p) => !p.bot && !p.departed && p.id !== me.value?.id,
  ),
)
function postSocial() {
  if (social.value.trim()) {
    store.send('social', { value: social.value })
    social.value = ''
  }
}

// 提交规则问题后清空草稿，模板只绑定这个处理函数。
function askGameMaster() {
  const value = question.value.trim()
  if (!value) return
  store.send('ask_gm', { value })
  question.value = ''
}
</script>
<template>
  <header class="page-heading">
    <div>
      <span class="muted"
        >{{ entry.name }} · {{ entry.boards[room.board]?.name }}</span
      >
      <h1>{{ room.name }}</h1>
    </div>
    <div class="room-tools">
      <button
        v-if="host && game?.winner"
        class="primary"
        @click="store.send('again')"
      >
        再来一局
      </button>
      <RuleReader :entry="entry" /><span class="tag">{{
        game ? game.winner || (game.paused ? '已暂停' : '对局中') : '等待开局'
      }}</span>
    </div>
  </header>
  <div class="room-grid">
    <aside class="stack">
      <section class="surface">
        <h2>
          座位 <small>{{ room.members.length }} / {{ room.capacity }}</small>
        </h2>
        <ol class="seats">
          <li v-for="p in room.members" :key="p.id">
            <div>
              <div class="seat-heading">
                <span class="avatar" aria-hidden="true"
                  ><img :src="p.avatar || avatarUrl()" alt=""
                /></span>
                <strong>{{ p.name }}</strong>
                <small v-if="p.id === me?.id">我</small>
                <!-- 只使用游戏快照中已经公开的存活名单。 -->
                <span
                  v-if="game && !game.alive.includes(p.id)"
                  class="eliminated-badge"
                >
                  <CircleX :size="15" aria-hidden="true" />出局
                </span>
              </div>
              <div class="muted">
                {{
                  [
                    p.id === room.host ? '房主' : '',
                    host && p.bot ? 'AI · ' + p.personality : '',
                    p.departed ? '已离席' : !p.online ? '离线' : '',
                    game
                      ? game.alive.includes(p.id)
                        ? '存活'
                        : ''
                      : p.ready
                        ? '已准备'
                        : '',
                    p.muted ? '闲聊禁言' : '',
                    game?.speaker === p.id ? '正在发言' : '',
                  ]
                    .filter(Boolean)
                    .join(' · ')
                }}
              </div>
            </div>
            <button
              v-if="host && !game && p.bot"
              @click="store.send('remove_ai', { value: p.id })"
            >
              移除
            </button>
            <button
              v-if="host && !p.bot && p.id !== me?.id"
              @click="store.send('mute', { value: p.id })"
            >
              {{ p.muted ? '解禁' : '禁言' }}
            </button>
          </li>
        </ol>
        <button
          v-if="!game && !host"
          class="primary"
          @click="store.send('ready')"
        >
          {{ me?.ready ? '取消准备' : '准备' }}
        </button>
        <button
          v-if="!game && host"
          class="primary"
          :disabled="room.members.length !== room.capacity"
          @click="store.send('start')"
        >
          开始对局
        </button>
        <button
          v-if="game && host && !game.winner"
          @click="store.send(game.paused ? 'resume' : 'pause')"
        >
          {{ game.paused ? '继续游戏' : '暂停游戏' }}
        </button>
      </section>
      <details v-if="host && !game" class="surface" open>
        <summary>房间设置</summary>
        <label
          >版型<select
            :value="room.board"
            @change="changeSetting('board', $event)"
          >
            <option
              v-for="(b, id) in entry.boards"
              :key="id"
              :value="id"
              :disabled="b.player_count < room.members.length"
            >
              {{ b.name }}
            </option>
          </select></label
        >
        <label
          >主持模式<select
            :value="room.mode"
            @change="changeSetting('mode', $event)"
          >
            <option :value="0">系统主持</option>
            <option :value="1" :disabled="!store.state?.ai">AI 旁白</option>
            <option :value="2" :disabled="!store.state?.ai">智能主持</option>
          </select></label
        >
        <template v-if="store.state?.ai"
          ><label
            >AI 昵称<input
              v-model="botName"
              maxlength="24"
              placeholder="留空随机生成昵称"
          /></label>
          <label
            >人格<select v-model="personality">
              <option
                v-for="p in ['稳健', '多疑', '主动', '冷静', '自定义']"
                :key="p"
              >
                {{ p }}
              </option>
            </select></label
          >
          <div v-if="personality === '自定义'">
            <label v-for="t in traitLabels" :key="t"
              >{{ t
              }}<select v-model="traits[t]">
                <option
                  v-for="(s, i) in ['非常低', '低', '一般', '高', '非常高']"
                  :key="s"
                  :value="i + 1"
                >
                  {{ s }}
                </option>
              </select></label
            >
          </div>
          <button
            :disabled="room.members.length >= room.capacity"
            @click="addPlayer"
          >
            添加 AI 玩家
          </button></template
        >
        <p v-else class="muted">当前为真人模式。配置服务端模型后可添加 AI。</p>
      </details>
      <details class="surface">
        <summary>房间管理</summary>
        <label v-if="host && targetMembers.length"
          >接任房主<select v-model="successor">
            <option value="">请选择</option>
            <option v-for="p in targetMembers" :key="p.id" :value="p.id">
              {{ p.name }}
            </option>
          </select></label
        >
        <button
          v-if="host && targetMembers.length"
          :disabled="!successor"
          @click="store.send('transfer', { value: successor })"
        >
          转让房主
        </button>
        <button
          :disabled="host && !!targetMembers.length && !successor"
          @click="store.send('leave', { value: successor })"
        >
          {{ host && targetMembers.length ? '转让并退出' : '退出房间' }}
        </button>
      </details>
    </aside>
    <div class="stack">
      <section class="surface">
        <div class="list-row">
          <h2>游戏交流</h2>
          <select v-if="game" v-model="round" aria-label="历史轮次">
            <option :value="0">当前轮</option>
            <option v-for="i in game.day" :key="i" :value="i">
              第 {{ i }} 轮
            </option>
          </select>
        </div>
        <div v-if="game" class="messages game-log">
          <p v-for="e in history" :key="e.id">
            <b>{{ e.speaker ? name(e.speaker) : '主持' }}</b> {{ e.text }}
          </p>
        </div>
        <p v-else class="empty">座位满员、真人准备后，由房主开始。</p>
      </section>
      <GameActions v-if="game && !game.winner" :game="game" :room="room" />
      <section class="surface">
        <h2>自由闲聊</h2>
        <p class="muted">请勿在闲聊中传递对局线索。</p>
        <div class="messages">
          <p v-for="m in room.social" :key="m.id">
            <b>{{ m.name }}</b> {{ m.text }}
          </p>
        </div>
        <form class="inline" @submit.prevent="postSocial">
          <input
            v-model="social"
            maxlength="400"
            :disabled="me?.muted"
            placeholder="房间闲聊"
          /><button :disabled="me?.muted || !social.trim()">发送</button>
        </form>
      </section>
    </div>
    <aside class="stack">
      <SpeechOrder :room="room" />
      <section v-if="game" class="surface identity">
        <div class="eyebrow">第 {{ game.day }} 轮 · {{ game.phase }}</div>
        <h2>我的身份</h2>
        <ActionSurface
          :trigger="game.session + ':role'"
          title="查看身份"
          remember
          ><h3>{{ roleTitle }}</h3>
          <p v-if="game.team">狼队 · {{ game.team.map(name).join('、') }}</p>
          <p v-if="game.potions">
            解药 {{ Number(game.potions.antidote) }} · 毒药
            {{ Number(game.potions.poison) }}
          </p>
        </ActionSurface>
        <ActionSurface
          v-if="elimination"
          :trigger="elimination.id"
          title="出局通知"
          remember
          ><p>{{ elimination.text }}</p></ActionSurface
        >
        <details v-if="privateNotes.length" :key="game.session">
          <summary>私密消息（{{ privateNotes.length }}）</summary>
          <div class="messages" aria-live="polite">
            <p v-for="e in privateNotes.slice().reverse()" :key="e.id">
              <template v-if="e.question"
                ><strong>{{ e.question }}</strong
                ><br /></template
              >{{ e.text }}
            </p>
          </div>
        </details>
      </section>
      <section v-if="game?.winner" class="surface">
        <h2>{{ game.winner }}</h2>
        <ActionSurface
          v-if="host || !acknowledged"
          :trigger="game.session"
          title="对局结算"
        >
          <h3>{{ game.winner }}</h3>
          <template v-if="!acknowledged || host"
            ><p v-for="(r, p) in game.reveal" :key="p">
              {{ name(p) }} · {{ role(r) }}
            </p></template
          >
          <button v-if="host" class="primary" @click="store.send('again')">
            再来一局</button
          ><button v-else-if="!acknowledged" @click="acknowledged = true">
            确认结果
          </button>
        </ActionSurface>
      </section>
      <details v-if="game" class="surface">
        <summary>公开投票历史</summary>
        <p v-for="v in votes" :key="v.id">第 {{ v.day }} 轮 · {{ v.text }}</p>
      </details>
      <details v-if="game?.role === 'werewolf'" class="surface">
        <summary>已授权的狼队记录</summary>
        <p
          v-for="e in game.events.filter((e) =>
            ['faction', 'wolf_votes'].includes(e.kind),
          )"
          :key="e.id"
        >
          第 {{ e.day }} 夜 · {{ e.speaker ? name(e.speaker) : '' }}
          {{ e.text }}
        </p>
      </details>
      <form
        v-if="room.mode === 2 && game && !game.winner"
        class="surface"
        @submit.prevent="askGameMaster"
      >
        <label>询问主持规则<input v-model="question" maxlength="150" /></label
        ><button :disabled="!question.trim()">提问</button>
      </form>
      <details v-for="a in room.archives" :key="a.session" class="surface">
        <summary>上局记录 · {{ a.winner }}</summary>
        <div class="messages">
          <p v-for="e in a.events" :key="e.id">
            第 {{ e.day }} 轮 · {{ e.speaker ? a.names[e.speaker] : '' }}
            {{ e.text }}
          </p>
        </div>
      </details>
    </aside>
  </div>
</template>
