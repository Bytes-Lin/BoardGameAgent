// 公共导航切换全站主题；已有的自动模式仍按设备状态计算实际配色。
import { computed, ref, watchEffect } from 'vue'

const themeOptions = {
  light: '浅色',
  dark: '深色',
  system: '跟随系统',
  clock: '跟随时间',
} as const
type Theme = keyof typeof themeOptions
const stored = localStorage.getItem('boardgame.theme')
export const theme = ref<Theme>(
  stored && Object.hasOwn(themeOptions, stored) ? (stored as Theme) : 'light',
)
const media = window.matchMedia('(prefers-color-scheme: dark)')
const systemDark = ref(media.matches)
const hour = ref(new Date().getHours())
export const isDark = computed(() =>
  theme.value === 'system'
    ? systemDark.value
    : theme.value === 'clock'
      ? hour.value < 6 || hour.value >= 18
      : theme.value === 'dark',
)

// 外壳挂载时接管主题，返回清理函数以释放系统监听器和时钟。
export function startTheme() {
  const updateSystem = () => {
    systemDark.value = media.matches
  }
  updateSystem()
  media.addEventListener('change', updateSystem)
  const timer = window.setInterval(() => {
    hour.value = new Date().getHours()
  }, 60000)
  const stop = watchEffect(() => {
    localStorage.setItem('boardgame.theme', theme.value)
    document.documentElement.dataset.theme = isDark.value ? 'dark' : 'light'
    document
      .querySelector('meta[name="theme-color"]')
      ?.setAttribute('content', isDark.value ? '#303649' : '#ffffff')
  })
  return () => {
    stop()
    media.removeEventListener('change', updateSystem)
    window.clearInterval(timer)
  }
}
