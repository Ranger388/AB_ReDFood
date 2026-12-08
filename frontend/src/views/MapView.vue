<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRecommendationStore } from '@/stores/recommendation'
import { useUiStore } from '@/stores/ui'
import type { RouteMode } from '@/types'
import { formatHours, restaurantMeta } from '@/utils/display'

const store = useRecommendationStore()
const ui = useUiStore()
const imageBroken = ref(new Set<string>())

const routeModes: Array<{ key: RouteMode; label: string }> = [
  { key: 'walking', label: '步行' },
  { key: 'driving', label: '驾车' },
  { key: 'transit', label: '公交' },
]

const restaurants = computed(() => store.restaurants)
const selected = computed(() => store.selectedItem)

const mapSource = computed(() => {
  if (store.mapState?.provider === 'mock') {
    return store.degraded ? '种子 POI · 降级' : '种子 POI · 演示'
  }
  return store.mapState?.available ? '地图服务可用' : '地图暂不可用'
})

const routeTitle = computed(() =>
  store.selectedItem ? `当前位置 → ${store.selectedItem.title}` : '当前位置 → 目的地',
)

const selectionMeta = computed(() => (selected.value ? restaurantMeta(selected.value) : []))

function markImageBroken(id: string) {
  imageBroken.value = new Set([...imageBroken.value, id])
}

function locate() {
  if (!store.hasResults) {
    ui.toast('先回对话提交一次需求，地图会使用返回餐馆的经纬度绘制点位。')
    return
  }
  ui.toast('当前使用推荐结果中的种子 POI 坐标，尚未接入真实定位服务。')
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
            <button
              class="tool-btn"
              type="button"
              :disabled="!restaurants.length"
              @click="store.showRoute()"
            >
              <svg class="icon"><use href="#i-route" /></svg>
              路线
            </button>
          </div>
        </div>

        <div class="user-marker" style="left: 50%; top: 50%">
          <span class="user-dot"></span>
          <span class="user-label">你在这里</span>
        </div>

        <button
          v-for="(item, index) in restaurants"
          :key="item.id"
          class="map-marker"
          :class="{ active: store.selectedRestaurant === item.id }"
          type="button"
          :style="store.mapPosition(item)"
          :aria-label="item.title"
          @click.stop="store.selectRestaurant(item.id)"
        >
          {{ index + 1 }}
        </button>

        <div v-if="store.degraded" class="map-degraded">
          <svg class="icon"><use href="#i-alert" /></svg>
          <span>{{ store.degradedText }}</span>
        </div>

        <div v-else-if="!store.hasResults" class="map-degraded is-idle">
          <svg class="icon"><use href="#i-pin" /></svg>
          <span>尚无推荐点位。回到对话提交需求后，餐馆会按经纬度出现在这里。</span>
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
          <p>地图点位与列表同步选中，坐标来自本次推荐快照。</p>
        </div>
        <span class="map-source">{{ mapSource }}</span>
      </div>

      <div v-if="!store.hasResults" class="map-demo-note">
        当前没有推荐结果。回到对话提交需求后，这里会同步后端返回的餐馆。
      </div>

      <div v-else-if="!restaurants.length" class="map-demo-note">
        这次需求只返回了食谱，没有可展示的餐馆点位。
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
              v-if="item.image_url && !imageBroken.has(item.id)"
              :src="item.image_url"
              :alt="item.title"
              loading="lazy"
              @error="markImageBroken(item.id)"
            />
            <svg v-else class="icon"><use href="#i-utensils" /></svg>
          </span>
          <span class="map-place-copy">
            <strong>{{ item.title }}</strong>
            <small>{{ restaurantMeta(item).slice(0, 3).join(' · ') }}</small>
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
        <p>{{ formatHours(selected.business_hours) }}</p>
        <div class="map-selection-foot">
          <span>{{ selectionMeta.join(' · ') }}</span>
          <button class="primary-btn" type="button" @click="store.showRoute(selected.id)">
            查看路线
          </button>
        </div>
      </div>
    </aside>
  </div>
</template>
