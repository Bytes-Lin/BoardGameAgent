<!-- 平台大厅按注册目录展示版型；房间恢复与进入共用同一个服务端快照。 -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Dices, Plus, Search, X } from 'lucide-vue-next'
import { useConnectionStore } from '../stores/connection'
import RoomView from './RoomView.vue'
import DialogTitle from '../components/DialogTitle.vue'

const store = useConnectionStore()
const nickname = ref(localStorage.getItem('boardgame.name') || '')
const selectedGame = ref('')
const board = ref('')
const filter = ref('')
const dialog = ref<HTMLDialogElement | null>(null)
const joiningRoom = ref('')
const dialogOpen = ref(false)
const visibleRooms = computed(
  () =>
    store.state?.rooms.filter(
      (r) =>
        r.name.includes(filter.value.trim()) ||
        store.catalog.some(
          (g) =>
            g.id === r.game_id &&
            g.boards[r.board]?.name.includes(filter.value.trim()),
        ),
    ) || [],
)
watch(
  () => store.state?.profile,
  (value) => {
    if (value) nickname.value = value
  },
  { immediate: true },
)
const entry = computed(() =>
  store.catalog.find((g) => g.id === selectedGame.value),
)
watch(
  () => store.catalog,
  (items) => {
    if (!selectedGame.value && items[0]) selectedGame.value = items[0].id
  },
  { immediate: true },
)
watch(
  entry,
  (g) => {
    if (g) board.value = g.default_board
  },
  { immediate: true },
)
const setup = computed(() => entry.value?.boards[board.value])
const roomEntry = computed(() =>
  store.catalog.find((g) => g.id === store.state?.room?.game_id),
)
// 老玩家可直接加入；没有昵称的玩家在同一个弹窗里补填后继续。
function openEntry(room = '') {
  joiningRoom.value = room
  nickname.value =
    store.state?.profile || localStorage.getItem('boardgame.name') || ''
  if (room && nickname.value.trim()) {
    enter(room)
    return
  }
  store.error = ''
  dialog.value?.showModal()
  dialogOpen.value = true
}
watch(dialog, (element) => {
  if (!element) dialogOpen.value = false
})

function enter(room: string) {
  if (!nickname.value.trim()) {
    store.error = '请先填写昵称。'
    return
  }
  store.send(room ? 'join' : 'create', {
    game: selectedGame.value,
    board: board.value,
    room: room || '',
    value: nickname.value.trim(),
  })
}
</script>

<template>
  <p
    v-if="
      store.error &&
      !dialogOpen &&
      store.error !== store.state?.room?.start_warning
    "
    role="alert"
    class="alert"
  >
    {{ store.error }} <button @click="store.error = ''">关闭</button>
  </p>
  <p v-if="!store.state || !store.catalog.length" role="status">
    正在连接大厅… <RouterLink to="/status">查看服务连接</RouterLink>
  </p>
  <RoomView
    v-else-if="store.state.room && roomEntry"
    :key="store.state.room.id"
    :room="store.state.room"
    :entry="roomEntry"
  />
  <section v-else class="lobby">
    <header class="page-heading">
      <h1>游戏大厅</h1>
      <button class="primary with-icon" @click="openEntry()">
        <Plus :size="17" aria-hidden="true" />创建房间
      </button>
    </header>
    <section class="surface room-list" aria-labelledby="room-list-title">
      <div class="list-heading">
        <h2 id="room-list-title">
          房间列表 <small class="count">{{ visibleRooms.length }}</small>
        </h2>
        <label v-if="store.state.rooms.length" class="filter">
          <Search :size="16" aria-hidden="true" />
          <input
            v-model="filter"
            aria-label="筛选房间"
            placeholder="按房名或版型筛选"
          />
        </label>
      </div>
      <div v-if="!store.state.rooms.length" class="lobby-empty">
        <span class="empty-dice"
          ><Dices :size="38" :stroke-width="1.6" aria-hidden="true"
        /></span>
        <h3>暂无房间</h3>
        <p>创建第一桌，邀请朋友一起加入。</p>
      </div>
      <p v-else-if="!visibleRooms.length" class="empty">没有匹配的房间。</p>
      <article v-for="r in visibleRooms" :key="r.id" class="list-row">
        <div>
          <strong>{{ r.name }}</strong>
          <div class="muted">
            {{ r.count }} / {{ r.capacity }} 人 ·
            {{ r.playing ? '对局中' : '等待开局' }}
          </div>
        </div>
        <button
          :disabled="r.playing || r.count >= r.capacity"
          @click="openEntry(r.id)"
        >
          加入
        </button>
      </article>
    </section>
    <dialog
      ref="dialog"
      class="surface action-dialog"
      aria-labelledby="entry-title"
      @close="dialogOpen = false"
    >
      <div class="dialog-heading">
        <DialogTitle id="entry-title">{{
          joiningRoom ? '加入房间' : '创建房间'
        }}</DialogTitle>
        <button
          type="button"
          class="icon-button"
          aria-label="关闭弹窗"
          @click="dialog?.close()"
        >
          <X :size="18" aria-hidden="true" />
        </button>
      </div>
      <form @submit.prevent="enter(joiningRoom)">
        <label
          >玩家昵称<input
            v-model="nickname"
            maxlength="24"
            required
            placeholder="输入你的昵称"
        /></label>
        <template v-if="!joiningRoom">
          <label
            >桌游<select v-model="selectedGame">
              <option v-for="g in store.catalog" :key="g.id" :value="g.id">
                {{ g.name }}
              </option>
            </select></label
          >
          <label
            >游戏版型<select v-model="board">
              <option v-for="(b, id) in entry?.boards" :value="id" :key="id">
                {{ b.name }}
              </option>
            </select></label
          >
          <p v-if="setup && entry" class="roles-line">
            {{
              Object.entries(setup.role_counts)
                .map(([r, n]) => entry?.roles[r]?.name + ' × ' + n)
                .join(' · ')
            }}
          </p>
        </template>
        <p v-if="store.error" role="alert" class="alert">{{ store.error }}</p>
        <div class="form-actions">
          <button type="button" @click="dialog?.close()">取消</button>
          <button class="primary">
            {{ joiningRoom ? '加入房间' : '创建房间' }}
          </button>
        </div>
      </form>
    </dialog>
  </section>
</template>
