import { createRouter, createWebHistory } from 'vue-router'
import WorkspaceView from '@/views/WorkspaceView.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      name: 'workspace',
      component: WorkspaceView,
      meta: {
        title: '今晚吃什么',
        subtitle: '一个入口，同时决定在家做还是出去吃',
      },
    },
    {
      path: '/map',
      name: 'map',
      component: () => import('@/views/MapView.vue'),
      meta: {
        title: '附近地图',
        subtitle: '按位置查看推荐餐馆与路线',
      },
    },
    {
      path: '/profile',
      name: 'profile',
      component: () => import('@/views/ProfileView.vue'),
      meta: {
        title: '我的画像',
        subtitle: '口味、预算与健康约束',
      },
    },
    {
      path: '/sessions',
      name: 'sessions',
      component: () => import('@/views/SessionsView.vue'),
      meta: {
        title: '历史会话',
        subtitle: '回看之前的推荐结果',
      },
    },
    {
      path: '/sessions/:id',
      name: 'session-detail',
      component: () => import('@/views/SessionDetailView.vue'),
      meta: {
        title: '会话详情',
        subtitle: '当时的推荐快照',
      },
    },
  ],
})

export default router
