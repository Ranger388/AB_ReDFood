<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'
import { useUiStore } from '@/stores/ui'
import { useRecommendationStore } from '@/stores/recommendation'

const route = useRoute()
const ui = useUiStore()
const recommendation = useRecommendationStore()

const nav = [
  { to: '/', label: '对话', title: '对话推荐', icon: '#i-chat' },
  { to: '/map', label: '地图', title: '附近地图', icon: '#i-map' },
  { to: '/profile', label: '画像', title: '我的画像', icon: '#i-user' },
  { to: '/sessions', label: '历史', title: '历史会话', icon: '#i-history' },
]

const title = computed(() => (route.meta.title as string | undefined) ?? '今晚吃什么')
const subtitle = computed(
  () => (route.meta.subtitle as string | undefined) ?? '一个入口，同时决定在家做还是出去吃',
)
const providerMode = computed(() => {
  const provider = recommendation.mapState?.provider
  if (provider === 'amap') return '高德 · 实时'
  if (provider === 'mock') return 'Mock Provider'
  return 'Provider 待命'
})
</script>

<template>
  <svg class="svg-sprite" aria-hidden="true">
    <symbol id="i-chat" viewBox="0 0 24 24">
      <path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z" />
    </symbol>
    <symbol id="i-user" viewBox="0 0 24 24">
      <circle cx="12" cy="8" r="4" />
      <path d="M20 21a8 8 0 0 0-16 0" />
    </symbol>
    <symbol id="i-history" viewBox="0 0 24 24">
      <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
      <path d="M3 3v5h5" />
      <path d="M12 7v5l4 2" />
    </symbol>
    <symbol id="i-map" viewBox="0 0 24 24">
      <path d="m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3Z" />
      <path d="M9 3v15" />
      <path d="M15 6v15" />
    </symbol>
    <symbol id="i-plus" viewBox="0 0 24 24">
      <path d="M5 12h14" />
      <path d="M12 5v14" />
    </symbol>
    <symbol id="i-pin" viewBox="0 0 24 24">
      <path d="M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0Z" />
      <circle cx="12" cy="10" r="3" />
    </symbol>
    <symbol id="i-arrow-up" viewBox="0 0 24 24">
      <path d="m5 12 7-7 7 7" />
      <path d="M12 19V5" />
    </symbol>
    <symbol id="i-sparkles" viewBox="0 0 24 24">
      <path d="m12 3-1.9 5.8a2 2 0 0 1-1.3 1.3L3 12l5.8 1.9a2 2 0 0 1 1.3 1.3L12 21l1.9-5.8a2 2 0 0 1 1.3-1.3L21 12l-5.8-1.9a2 2 0 0 1-1.3-1.3Z" />
    </symbol>
    <symbol id="i-bookmark" viewBox="0 0 24 24">
      <path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16Z" />
    </symbol>
    <symbol id="i-x" viewBox="0 0 24 24">
      <path d="M18 6 6 18" />
      <path d="m6 6 12 12" />
    </symbol>
    <symbol id="i-route" viewBox="0 0 24 24">
      <circle cx="6" cy="19" r="3" />
      <path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15" />
      <circle cx="18" cy="5" r="3" />
    </symbol>
    <symbol id="i-navigation" viewBox="0 0 24 24">
      <polygon points="3 11 22 2 13 21 11 13 3 11" />
    </symbol>
    <symbol id="i-clock" viewBox="0 0 24 24">
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </symbol>
    <symbol id="i-leaf" viewBox="0 0 24 24">
      <path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 2 4.2 2 8a8 8 0 0 1-8 8Z" />
      <path d="M2 21c0-3 1.9-5.9 5.1-7.4A9.6 9.6 0 0 1 11.6 12" />
    </symbol>
    <symbol id="i-utensils" viewBox="0 0 24 24">
      <path d="M3 2v7c0 1.1.9 2 2 2h1a2 2 0 0 0 2-2V2" />
      <path d="M6 2v20" />
      <path d="M15 2v20" />
      <path d="M15 2a5 5 0 0 1 5 5v3a5 5 0 0 1-5 5" />
    </symbol>
    <symbol id="i-alert" viewBox="0 0 24 24">
      <path d="M10.3 3.7 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.7a2 2 0 0 0-3.4 0Z" />
      <path d="M12 9v4" />
      <path d="M12 17h.01" />
    </symbol>
    <symbol id="i-check" viewBox="0 0 24 24">
      <path d="m5 12 4 4L19 6" />
    </symbol>
    <symbol id="i-menu" viewBox="0 0 24 24">
      <path d="M4 6h16" />
      <path d="M4 12h16" />
      <path d="M4 18h16" />
    </symbol>
  </svg>

  <div class="app-shell">
    <aside class="rail">
      <RouterLink class="brand" to="/" title="食刻">
        <span class="brand-mark">食</span>
        <span class="brand-dot"></span>
      </RouterLink>

      <nav class="rail-nav" aria-label="主导航">
        <RouterLink
          v-for="item in nav"
          :key="item.to"
          class="rail-btn"
          :to="item.to"
          :title="item.title"
          active-class="active"
        >
          <svg class="icon"><use :href="item.icon" /></svg>
          <span>{{ item.label }}</span>
        </RouterLink>
      </nav>

      <RouterLink class="avatar" to="/profile" title="打开我的画像">林</RouterLink>
    </aside>

    <div class="main">
      <header class="topbar">
        <div class="title-block">
          <div class="title-row">
            <h1>{{ title }}</h1>
          </div>
          <p>{{ subtitle }}</p>
        </div>

        <div class="topbar-actions">
          <button
            class="location-chip"
            type="button"
            @click="ui.toast('当前定位：滨江 · 星光大道。定位失败时会回退到城市中心。')"
          >
            <svg class="icon"><use href="#i-pin" /></svg>
            <span>滨江 · 星光大道</span>
            <span class="chip-meta">3 km</span>
          </button>
          <span class="mode-chip"><i></i> {{ providerMode }}</span>
        </div>
      </header>

      <RouterView />
    </div>
  </div>

  <div class="toast" :class="{ show: ui.toastVisible }" role="status" aria-live="polite">
    {{ ui.toastText }}
  </div>
</template>
