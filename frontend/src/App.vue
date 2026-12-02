<!-- 公共导航持有连接与主题生命周期，头像始终链接到当前玩家的资料页。 -->
<script setup lang="ts">
import { computed, onMounted, onUnmounted } from 'vue'
import { Dice5, Moon, Sun, UserRound } from 'lucide-vue-next'
import { useConnectionStore } from './stores/connection'
import { isDark, startTheme, theme } from './theme'

const connection = useConnectionStore()
const themeHint = computed(() => (isDark.value ? '切换到浅色' : '切换到深色'))
const stopTheme = startTheme()
onMounted(connection.start)
onUnmounted(connection.stop)
onUnmounted(stopTheme)
</script>

<template>
  <header class="masthead">
    <div class="masthead-inner">
      <RouterLink class="brand" to="/" aria-label="BoardGame 游戏大厅">
        <span class="brand-mark"><Dice5 :size="23" aria-hidden="true" /></span
        >BoardGame
      </RouterLink>
      <nav aria-label="主导航">
        <RouterLink class="nav-link" to="/">游戏大厅</RouterLink>
        <RouterLink class="nav-link" to="/status">服务连接</RouterLink>
        <button
          class="icon-button theme-toggle"
          :aria-label="themeHint"
          :title="themeHint"
          @click="theme = isDark ? 'light' : 'dark'"
        >
          <component :is="isDark ? Moon : Sun" :size="20" aria-hidden="true" />
        </button>
        <RouterLink
          class="profile-link"
          to="/profile"
          aria-label="编辑个人资料"
          title="编辑个人资料"
        >
          <img
            v-if="connection.state?.avatar"
            :src="connection.state.avatar"
            alt=""
          />
          <UserRound v-else :size="20" aria-hidden="true" />
        </RouterLink>
      </nav>
    </div>
  </header>
  <main>
    <p v-if="connection.state?.room?.start_warning" class="alert" role="alert">
      {{ connection.state.room.start_warning }}
    </p>
    <RouterView />
  </main>
</template>
