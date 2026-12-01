<!-- 应用外壳持有连接的生命周期，后续切换页面也复用同一条 WebSocket。 -->
<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'
import { RouterView } from 'vue-router'
import { useConnectionStore } from './stores/connection'

const connection = useConnectionStore()
onMounted(connection.start)
onUnmounted(connection.stop)
</script>

<template>
  <header class="masthead">
    <div class="masthead-inner">
      <span class="brand-mark" aria-hidden="true">⚄</span>
      <span class="brand">BoardGame</span>
    </div>
  </header>
  <main><RouterView /></main>
</template>
