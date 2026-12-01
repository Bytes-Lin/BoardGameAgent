// 维护真实的健康检查和 WebSocket 握手状态，断开后按退避间隔重连。
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { z } from 'zod'

const health = z.object({ service: z.literal('BoardGame'), status: z.literal('ok') })
const welcome = z.object({ type: z.literal('CONNECTED') })
export type LinkState = 'checking' | 'online' | 'offline'

export const useConnectionStore = defineStore('connection', () => {
  const apiState = ref<LinkState>('checking')
  const wsState = ref<LinkState>('checking')
  const checkedAt = ref<Date | null>(null)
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
      const response = await fetch('/api/health', { signal: request.signal, cache: 'no-store' })
      if (!response.ok) throw new Error('health check failed')
      health.parse(await response.json())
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
        welcome.parse(JSON.parse(data))
        window.clearTimeout(handshakeTimer)
        wsState.value = 'online'
        retryDelay = 1000
      } catch {
        current.close(4000, 'Invalid handshake')
      }
    }
    current.onclose = () => {
      if (socket !== current) return
      window.clearTimeout(handshakeTimer)
      socket = undefined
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
  return { apiState, wsState, checkedAt, checkApi, start, stop }
})
