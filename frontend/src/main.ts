// 初始化应用级状态与页面路由，连接在应用挂载后统一建立。
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import ConnectionView from './views/ConnectionView.vue'
import TabletopView from './views/TabletopView.vue'
import ProfilePanel from './components/ProfilePanel.vue'
import './style.css'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'tabletop', component: TabletopView },
    { path: '/status', name: 'connection', component: ConnectionView },
    { path: '/profile', name: 'profile', component: ProfilePanel },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})
createApp(App).use(createPinia()).use(router).mount('#app')
