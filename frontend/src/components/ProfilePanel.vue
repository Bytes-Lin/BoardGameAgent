<!-- 匿名资料编辑器：本地裁剪头像，服务端验证后才更新公开资源。 -->
<script setup lang="ts">
import { computed, ref, onBeforeUnmount, watch } from 'vue'
import { set } from 'idb-keyval'
import { useConnectionStore } from '../stores/connection'
import { avatarNames, avatarUrl, savedPreset, type AvatarId } from '../avatars'
const store = useConnectionStore()
const nickname = ref(
  store.state?.profile || localStorage.getItem('boardgame.name') || '',
)
const preview = ref(''),
  picture = ref<HTMLImageElement | null>(null),
  offset = ref(50)
const message = ref(''),
  busy = ref(false)
const preset = ref<AvatarId | null>(null)
const filename = ref('')
const draftAvatar = computed(() => {
  if (preview.value) return preview.value
  if (preset.value) return avatarUrl(preset.value)
  // 已连接时以服务端分配或保存的头像为准，本地缓存仅用于离线预览。
  return store.state?.avatar || avatarUrl(savedPreset())
})
watch(
  () => store.state?.profile,
  (value) => {
    if (value) nickname.value = value
  },
)
function pick(file?: File) {
  if (!file) return
  if (file.size > 8_000_000) {
    message.value = '请选择小于 8 MB 的图片'
    return
  }
  if (preview.value) URL.revokeObjectURL(preview.value)
  preview.value = URL.createObjectURL(file)
  filename.value = file.name
  preset.value = null
  offset.value = 50
  message.value = ''
}
// 选择预设时释放之前上传的临时图片；只有保存才会向房间广播。
function choosePreset(id: AvatarId) {
  if (preview.value) URL.revokeObjectURL(preview.value)
  preview.value = ''
  preset.value = id
  filename.value = ''
  message.value = ''
}
function selectFile(event: Event) {
  const input = event.target as HTMLInputElement
  pick(input.files?.[0])
  input.value = ''
}
async function save() {
  const name = nickname.value.trim()
  if (!name) {
    message.value = '请输入昵称'
    return
  }
  if (!store.state || busy.value) return
  busy.value = true
  message.value = ''
  store.error = ''
  try {
    const selected = preset.value
    if (preview.value) {
      const img = picture.value
      if (!img || !img.complete || !img.naturalWidth) throw Error()
      const canvas = document.createElement('canvas')
      canvas.width = canvas.height = 256
      const ctx = canvas.getContext('2d')
      if (!ctx) throw Error()
      const size = Math.min(img.naturalHeight, img.naturalWidth)
      ctx.drawImage(
        img,
        ((img.naturalWidth - size) * offset.value) / 100,
        ((img.naturalHeight - size) * offset.value) / 100,
        size,
        size,
        0,
        0,
        256,
        256,
      )
      const blob = await new Promise<Blob>((resolve, reject) =>
        canvas.toBlob(
          (v) => (v ? resolve(v) : reject(Error())),
          'image/jpeg',
          0.85,
        ),
      )
      const response = await fetch('/api/avatar', {
        method: 'POST',
        headers: {
          Authorization: 'Bearer ' + localStorage.getItem('boardgame.session'),
        },
        body: blob,
      })
      if (!response.ok) throw Error()
      localStorage.removeItem('boardgame.avatarPreset')
      await set('boardgame.avatar', blob).catch(() => {})
      URL.revokeObjectURL(preview.value)
      preview.value = ''
      filename.value = ''
    }
    if (selected) localStorage.setItem('boardgame.avatarPreset', selected)
    store.send(
      'profile',
      selected ? { value: name, preset: selected } : { value: name },
    )
    message.value = '已提交资料'
  } catch {
    message.value = '头像保存失败，请重新选择图片或检查服务连接。'
  } finally {
    busy.value = false
  }
}
onBeforeUnmount(() => {
  if (preview.value) URL.revokeObjectURL(preview.value)
})
</script>
<template>
  <section class="profile-page">
    <header class="page-heading">
      <h1>个人资料</h1>
      <RouterLink to="/">{{
        store.state?.room ? '返回房间' : '返回大厅'
      }}</RouterLink>
    </header>
    <form class="surface" @submit.prevent="save">
      <fieldset class="profile-fields" :disabled="busy">
        <div class="profile-identity">
          <img
            ref="picture"
            class="avatar-preview"
            :src="draftAvatar"
            :style="{ objectPosition: offset + '% ' + offset + '%' }"
            alt="当前头像预览"
          />
          <label
            >显示昵称<input v-model="nickname" maxlength="24" required
          /></label>
        </div>
        <fieldset class="preset-picker">
          <legend>内置头像</legend>
          <label v-for="(label, id) in avatarNames" :key="id">
            <input
              type="radio"
              name="avatar"
              :checked="draftAvatar === avatarUrl(id)"
              @change="choosePreset(id)"
            />
            <img :src="avatarUrl(id)" alt="" /><span>{{ label }}</span>
          </label>
        </fieldset>
        <label class="upload-label">
          自定义头像
          <span class="upload-field">
            <span>{{ filename || '请上传本地文件' }}</span>
            <input
              type="file"
              accept="image/png,image/jpeg,image/webp"
              @change="selectFile"
            />
          </span>
        </label>
        <template v-if="preview"
          ><label
            >裁剪位置<input
              v-model.number="offset"
              type="range"
              min="0"
              max="100" /></label
        ></template>
      </fieldset>
      <p v-if="store.error" class="alert" role="alert">{{ store.error }}</p>
      <p v-else-if="message" role="status">{{ message }}</p>
      <p v-if="!store.state" role="status">正在连接，连接后即可保存资料。</p>
      <div class="form-actions">
        <button class="primary" :disabled="busy || !store.state">
          保存资料
        </button>
      </div>
    </form>
  </section>
</template>
