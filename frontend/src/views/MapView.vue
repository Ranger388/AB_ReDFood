<script setup lang="ts">
import { computed, ref } from 'vue'
import { restaurants } from '@/data/mock'
import { useRecommendationStore } from '@/stores/recommendation'
import { useUiStore } from '@/stores/ui'
import type { Restaurant, RouteMode } from '@/types'

const store = useRecommendationStore()
const ui = useUiStore()
const imageBroken = ref(new Set<string>())

const routeModes: Array<{ key: RouteMode; label: string }> = [
  { key: 'walk', label: '步行' },
  { key: 'drive', label: '驾车' },
  { key: 'transit', label: '公交' },
]

const mapSource = computed(() => {
  if (store.degraded) return '24h 缓存 · 降级'
  return store.routeVisible ? '高德路线 · 演示' : '缓存 + 高德 POI'
})

const routeTitle = computed(() =>
  store.selectedItem ? `星光大道 → ${store.selectedItem.title}` : '星光大道 → 目的地',
)

const selected = computed<Restaurant | null>(() =>
  store.selectedItem?.type === 'restaurant' ? store.selectedItem : null,
)

function markImageBroken(id: string) {
  imageBroken.value = new Set([...imageBroken.value, id])
}

function locate() {
  ui.toast('当前定位：滨江 · 星光大道。定位失败时会回退到城市中心。')
}
</script>

<template>
  <div class="map-layout">
    <section class="map-stage" aria-label="附近餐馆地图">
      <div class="map-canvas map-canvas-full" @click.self="store.selectRestaurant(null)">
        <div class="map-grid" @click="store.selectRestaurant(null)"></div>
        <div class="map-road road-a"></div>
        <div class="map-road road-b"></div>
        <div class="map-road road-c"></div>
        <span class="map-label label-a">星光大道</span>
        <span class="map-label label-b">滨江公园</span>
        <span class="map-label label-c">江南里</span>

        <div class="map-toolbar">
          <div>
            <span class="section-kicker">位置</span>
            <h2>周边 {{ restaurants.length }} 家餐馆</h2>
            <span class="map-source">{{ mapSource }}</span>
          </div>
          <div class="map-actions">
            <button class="tool-btn" type="button" @click="locate">
              <svg class="icon"><use href="#i-pin" /></svg>
              定位
            </button>
            <button class="tool-btn" type="button" @click="store.showRoute()">
              <svg class="icon"><use href="#i-route" /></svg>
              路线
            </button>
          </div>
        </div>

        <div class="user-marker" style="left: 18%; top: 64%">
          <span class="user-dot"></span>
          <span class="user-label">你在这里</span>
        </div>

        <button
          v-for="(item, index) in restaurants"
          :key="item.id"
          class="map-marker"
          :class="{ active: store.selectedRestaurant === item.id }"
          type="button"
          :style="{ left: `${item.x}%`, top: `${item.y}%` }"
          :aria-label="item.title"
          @click.stop="store.selectRestaurant(item.id)"
        >
          {{ index + 1 }}
        </button>

        <div v-if="store.degraded" class="map-degraded">
          <svg class="icon"><use href="#i-alert" /></svg>
          <span>高德服务超时，当前显示 24 小时缓存。</span>
        </div>

        <div v-if="store.routeVisible && selected" class="route-bar map-route-bar">
          <div class="route-summary">
            <span class="route-icon">
              <svg class="icon"><use href="#i-navigation" /></svg>
            </span>
            <div>
              <strong>{{ routeTitle }}</strong>
              <span>{{ store.routeText }}</span>
            </div>
          </div>
          <div class="route-modes">
            <button
              v-for="mode in routeModes"
              :key="mode.key"
              class="mode"
              :class="{ active: store.routeMode === mode.key }"
              type="button"
              @click="store.setRouteMode(mode.key)"
            >
              {{ mode.label }}
            </button>
          </div>
        </div>
      </div>
    </section>

    <aside class="map-side">
      <div class="map-side-head">
        <div>
          <span class="section-kicker">推荐</span>
          <h2>按位置排序</h2>
          <p>地图点位与列表同步选中，路线不打断推荐结果。</p>
        </div>
        <button class="tool-btn" type="button" @click="store.toggleDegraded()">
          {{ store.degraded ? '恢复' : '模拟降级' }}
        </button>
      </div>

      <div v-if="!store.hasResults" class="map-demo-note">
        当前展示演示 POI。回到对话提交需求后，这里会同步你的推荐结果。
      </div>

      <div class="map-place-list">
        <button
          v-for="item in restaurants"
          :key="item.id"
          class="map-place"
          :class="{ active: store.selectedRestaurant === item.id }"
          type="button"
          @click="store.selectRestaurant(item.id)"
        >
          <span class="map-place-thumb">
            <img
              v-if="!imageBroken.has(item.id)"
              :src="item.image"
              :alt="item.title"
              loading="lazy"
              @error="markImageBroken(item.id)"
            />
            <svg v-else class="icon"><use href="#i-utensils" /></svg>
          </span>
          <span class="map-place-copy">
            <strong>{{ item.title }}</strong>
            <small>{{ item.meta.join(' · ') }}</small>
            <em>{{ item.reason }}</em>
          </span>
          <span class="map-place-score">{{ Math.round(item.score * 100) }}%</span>
        </button>
      </div>

      <div v-if="selected" class="map-selection">
        <div class="map-selection-head">
          <div>
            <strong>{{ selected.title }}</strong>
            <span>{{ selected.address }}</span>
          </div>
          <button
            class="icon-btn"
            type="button"
            title="关闭详情"
            @click="store.selectRestaurant(null)"
          >
            <svg class="icon"><use href="#i-x" /></svg>
          </button>
        </div>
        <p>{{ selected.hours }} · {{ selected.meta[1] }}</p>
        <div class="map-selection-foot">
          <span>{{ selected.meta.join(' · ') }}</span>
          <button class="primary-btn" type="button" @click="store.showRoute(selected.id)">
            查看路线
          </button>
        </div>
      </div>
    </aside>
  </div>
</template>
