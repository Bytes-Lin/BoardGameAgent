<!-- 启动首页分别显示 HTTP 与实时通道，便于定位代理或后端连接问题。 -->
<script setup lang="ts">
import { computed } from 'vue'
import { useConnectionStore, type LinkState } from '../stores/connection'

const connection = useConnectionStore()
const labels: Record<LinkState, string> = {
  online: '已连接', offline: '未连接', checking: '连接中',
}
const ready = computed(() => connection.apiState === 'online' && connection.wsState === 'online')
const disconnected = computed(() =>
  connection.apiState === 'offline' || connection.wsState === 'offline',
)
const time = new Intl.DateTimeFormat('zh-CN', { timeStyle: 'medium', hour12: false })
</script>

<template>
  <section class="connection-panel" aria-labelledby="connection-title">
    <h1 id="connection-title">服务连接</h1>
    <p class="summary" aria-live="polite">
      {{ ready ? '桌游服务已就绪。' : disconnected ? '请确认后端已启动，页面将自动重连。' : '正在连接桌游服务…' }}
    </p>
    <div class="channels">
      <div class="channel">
        <div><h2>后端接口</h2><code>GET /api/health</code></div>
        <span class="state" :class="connection.apiState">{{ labels[connection.apiState] }}</span>
      </div>
      <div class="channel">
        <div><h2>实时通道</h2><code>WebSocket /ws</code></div>
        <span class="state" :class="connection.wsState">{{ labels[connection.wsState] }}</span>
      </div>
    </div>
    <footer class="panel-footer">
      <span>接口最近检查 · {{ connection.checkedAt ? time.format(connection.checkedAt) : '等待响应' }}</span>
      <a href="/api/docs">查看接口文档 <span aria-hidden="true">↗</span></a>
    </footer>
  </section>
</template>
