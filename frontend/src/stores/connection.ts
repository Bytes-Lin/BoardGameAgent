// 维护真实的健康检查和 WebSocket 握手状态，断开后按退避间隔重连。
import { defineStore } from 'pinia'
import { ref, shallowRef } from 'vue'
import { z } from 'zod'
import {
  catalogSchema,
  frameSchema,
  type Entry,
  type PlatformState,
} from '../protocol'

const health = z.object({
  service: z.literal('BoardGame'),
  status: z.literal('ok'),
})
export type LinkState = 'checking' | 'online' | 'offline'

export const useConnectionStore = defineStore('connection', () => {
  const apiState = ref<LinkState>('checking')
  const wsState = ref<LinkState>('checking')
  const checkedAt = ref<Date | null>(null)
  const state = shallowRef<PlatformState | null>(null)
  const catalog = shallowRef<Entry[]>([])
  const error = ref('')
  let credential = localStorage.getItem('boardgame.session') || ''
  let active = false
  let socket: WebSocket | undefined
  let probe: AbortController | undefined
  let pollTimer: number | undefined
  let retryTimer: number | undefined
  let handshakeTimer: number | undefined
  let retryDelay = 1000

  async function checkApi() {
    if (!active || probe) return
    const request = new AbortController()
    probe = request
    const timeout = window.setTimeout(() => request.abort(), 5000)
    try {
      const response = await fetch('/api/health', {
        signal: request.signal,
        cache: 'no-store',
      })
      if (!response.ok) throw new Error('health check failed')
      health.parse(await response.json())
      if (!catalog.value.length) {
        const games = await fetch('/api/games', { signal: request.signal })
        const entries = catalogSchema.parse(await games.json())
        if (probe === request) catalog.value = entries
      }
      if (probe === request) apiState.value = 'online'
    } catch {
      if (probe === request) apiState.value = 'offline'
    } finally {
      window.clearTimeout(timeout)
      if (probe === request) {
        checkedAt.value = new Date()
        probe = undefined
      }
    }
  }

  function connect() {
    if (!active || socket) return
    const url = new URL('/ws', window.location.href)
    url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
    const current = new WebSocket(url)
    socket = current
    handshakeTimer = window.setTimeout(() => current.close(), 6000)
    current.onmessage = ({ data }) => {
      if (socket !== current) return
      try {
        // 收到应用层确认后才标记在线，避免把代理握手误认为后端已就绪。
        const frame = frameSchema.parse(JSON.parse(data))
        if (frame.type === 'CONNECTED') {
          current.send(JSON.stringify({ op: 'auth', token: credential }))
        } else if (frame.type === 'AUTH') {
          if (credential && credential !== frame.token)
            error.value = '原会话已失效，已建立新的匿名身份。'
          credential = frame.token
          localStorage.setItem('boardgame.session', credential)
          window.clearTimeout(handshakeTimer)
          wsState.value = 'online'
          retryDelay = 1000
        } else if (frame.type === 'STATE') {
          // 开局校验由房间公告统一展示，并随座位修正清除。
          if (error.value && error.value === state.value?.room?.start_warning)
            error.value = ''
          // 只缓存服务端已接受的昵称，避免重名失败后覆盖原资料。
          if (frame.data.profile && frame.data.profile !== state.value?.profile)
            localStorage.setItem('boardgame.name', frame.data.profile)
          state.value = frame.data
        } else {
          error.value =
            frame.message === state.value?.room?.start_warning
              ? ''
              : frame.message
        }
      } catch {
        current.close(4000, 'Invalid handshake')
      }
    }
    current.onclose = () => {
      if (socket !== current) return
      window.clearTimeout(handshakeTimer)
      socket = undefined
      state.value = null
      wsState.value = 'offline'
      retryTimer = window.setTimeout(connect, retryDelay)
      retryDelay = Math.min(10000, retryDelay * 2)
    }
  }

  function start() {
    if (active) return
    active = true
    apiState.value = wsState.value = 'checking'
    retryDelay = 1000
    void checkApi()
    connect()
    pollTimer = window.setInterval(checkApi, 10000)
  }

  function stop() {
    // 先解除所有权，旧请求或关闭事件不能覆盖下一次启动后的状态。
    active = false
    window.clearInterval(pollTimer)
    window.clearTimeout(retryTimer)
    window.clearTimeout(handshakeTimer)
    probe?.abort()
    probe = undefined
    const previous = socket
    socket = undefined
    previous?.close()
  }
  function send(
    op: string,
    fields: Record<
      string,
      string | string[] | number | Record<string, number>
    > = {},
  ) {
    if (!socket || socket.readyState !== WebSocket.OPEN || !state.value) {
      error.value = '连接中断，请等待重连。'
      return
    }
    error.value = ''
    // 局域网 HTTP 不一定提供 crypto.randomUUID，getRandomValues 可用于请求去重。
    const nonce = Array.from(crypto.getRandomValues(new Uint32Array(4))).join(
      '-',
    )
    socket.send(
      JSON.stringify({
        op,
        room: state.value.room?.id || '',
        session: state.value.room?.game?.session || '',
        nonce,
        ...fields,
      }),
    )
  }
  return {
    apiState,
    wsState,
    checkedAt,
    state,
    catalog,
    error,
    checkApi,
    start,
    stop,
    send,
  }
})
