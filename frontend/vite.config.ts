// 开发代理保持浏览器同源，生产构建由 FastAPI 在同一端口提供。
import { fileURLToPath } from 'node:url'
import vue from '@vitejs/plugin-vue'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const projectRoot = fileURLToPath(new URL('../', import.meta.url))
  const env = loadEnv(mode, projectRoot, 'BOARDGAME_')
  const target = env.BOARDGAME_BACKEND_URL || 'http://127.0.0.1:' + (env.BOARDGAME_PORT || '8000')
  return {
    plugins: [vue()],
    server: {
      host: '0.0.0.0',
      port: 5173,
      strictPort: true,
      proxy: {
        '/api': { target },
        '/ws': { target, ws: true, changeOrigin: false },
      },
    },
  }
})
