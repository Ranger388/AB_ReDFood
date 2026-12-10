<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRecommendationStore } from '@/stores/recommendation'
import { useUiStore } from '@/stores/ui'
import type { RouteMode } from '@/types'
import { formatDateTime, formatHours, restaurantMeta } from '@/utils/display'
import {
  hasAmapKey,
  loadAmap,
  type AmapMap,
  type AmapMarker,
  type AmapNamespace,
} from '@/utils/amap'

const store = useRecommendationStore()
const ui = useUiStore()
const imageBroken = ref(new Set<string>())
const mapEl = ref<HTMLElement | null>(null)
const amap = ref<AmapNamespace | null>(null)
const mapInstance = ref<AmapMap | null>(null)
const mapReady = ref(false)
const mapError = ref('')
const hasKey = hasAmapKey()
const markers: AmapMarker[] = []
let routeLine: unknown = null
let userMarker: AmapMarker | null = null

const routeModes: Array<{ key: RouteMode; label: string }> = [
  { key: 'walking', label: '步行' },
  { key: 'driving', label: '驾车' },
  { key: 'transit', label: '公交' },
]

const restaurants = computed(() => store.restaurants)
const selected = computed(() => store.selectedItem)

const mapSource = computed(() => {
  if (hasKey && mapReady.value) return '高德底图 · 实时'
  if (hasKey && mapError.value) return '高德不可用 · 种子点位'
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

function videoDuration(seconds: number | null): string {
  if (!seconds || seconds <= 0) return ''
  const minutes = Math.floor(seconds / 60)
  return `${minutes}:${String(seconds % 60).padStart(2, '0')}`
}

function renderMarkers() {
  const map = mapInstance.value
  const ns = amap.value
  if (!map || !ns) return
  for (const marker of markers) marker.setMap(null)
  markers.length = 0
  store.restaurants.forEach((item, index) => {
    const active = store.selectedRestaurant === item.id ? ' is-active' : ''
    const marker = new ns.Marker({
      position: [item.location.lng, item.location.lat],
      title: item.title,
      anchor: 'bottom-center',
      content: `<button class="amap-pin${active}" type="button">${index + 1}</button>`,
    })
    marker.on('click', () => store.selectRestaurant(item.id))
    markers.push(marker)
  })
  if (!markers.length) return
  for (const marker of markers) marker.setMap(map)
  if (markers.length > 1 && !store.selectedRestaurant) {
    requestAnimationFrame(() => {
      map.setFitView(markers, false, [72, 72, 72, 72], 16)
    })
  }
}

function drawRoute() {
  const map = mapInstance.value
  const ns = amap.value
  if (!map || !ns) return
  if (routeLine) {
    map.remove(routeLine)
    routeLine = null
  }
  const polyline = store.routePlan?.polyline
  if (!polyline) return
  const path = polyline
    .split(';')
    .map((pair) => pair.split(',').map(Number))
    .filter((pair) => pair.length === 2 && pair.every(Number.isFinite))
    .map((pair) => [pair[0], pair[1]])
  if (path.length < 2) return
  routeLine = new ns.Polyline({
    path,
    strokeColor: '#a8613b',
    strokeWeight: 5,
    strokeOpacity: 0.85,
    lineJoin: 'round',
  })
  map.add(routeLine)
}

async function initMap() {
  if (!hasKey) return
  try {
    const ns = await loadAmap()
    amap.value = ns
    await nextTick()
    if (!mapEl.value) return
    mapInstance.value = new ns.Map(mapEl.value, {
      zoom: 14,
      center: [store.origin.lng, store.origin.lat],
      viewMode: '2D',
      mapStyle: 'amap://styles/whitesmoke',
    })
    mapReady.value = true
    renderMarkers()
  } catch (error) {
    mapError.value = error instanceof Error ? error.message : '高德地图加载失败'
  }
}

function locate() {
  if (!navigator.geolocation) {
    ui.toast('当前浏览器不支持定位')
    return
  }
  navigator.geolocation.getCurrentPosition(
    (position) => {
      const { latitude, longitude } = position.coords
      store.setOrigin(latitude, longitude)
      mapInstance.value?.setCenter([longitude, latitude])
      const ns = amap.value
      const map = mapInstance.value
      if (ns && map) {
        userMarker?.setMap(null)
        userMarker = new ns.Marker({
          position: [longitude, latitude],
          anchor: 'center',
          content: '<span class="amap-user-dot"></span>',
        })
        userMarker.setMap(map)
      }
      ui.toast('已更新当前位置')
    },
    () => ui.toast('定位失败，继续使用默认位置'),
    { enableHighAccuracy: true, timeout: 8000 },
  )
}

watch(
  () => store.restaurants,
  () => renderMarkers(),
)

watch(
  () => store.selectedRestaurant,
  (id) => {
    renderMarkers()
    const item = store.restaurants.find((entry) => entry.id === id)
    if (item && mapInstance.value) {
      mapInstance.value.setCenter([item.location.lng, item.location.lat])
    }
  },
)

watch(
  () => store.routePlan,
  () => drawRoute(),
  { deep: true },
)

onMounted(() => {
  void initMap()
})

onBeforeUnmount(() => {
  for (const marker of markers) marker.setMap(null)
  markers.length = 0
  mapInstance.value?.destroy()
  mapInstance.value = null
})
</script>

<template>
  <div class="map-layout">
    <section class="map-stage" aria-label="附近餐馆地图">
      <div class="map-canvas map-canvas-full" @click.self="store.selectRestaurant(null)">
        <div v-show="hasKey && !mapError" ref="mapEl" class="amap-host"></div>

        <template v-if="!hasKey || mapError">
          <div class="map-grid" @click="store.selectRestaurant(null)"></div>
          <div class="map-road road-a"></div>
          <div class="map-road road-b"></div>
          <div class="map-road road-c"></div>
          <span class="map-label label-a">星光大道</span>
          <span class="map-label label-b">滨江公园</span>
          <span class="map-label label-c">江南里</span>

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
        </template>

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

        <div class="visit-block">
          <div class="visit-head">
            <strong>探店记录</strong>
            <span>
              {{ store.visitLoading ? '加载中' : `${store.visitRecords.length} 条 · 演示数据` }}
            </span>
          </div>
          <p v-if="store.visitError" class="visit-empty">{{ store.visitError }}</p>
          <p v-else-if="!store.visitLoading && !store.visitRecords.length" class="visit-empty">
            暂无探店记录
          </p>
          <div v-else class="visit-list">
            <article
              v-for="record in store.visitRecords.slice(0, 3)"
              :key="record.id"
              class="visit-card"
            >
              <div class="visit-meta">
                <strong>{{ record.blogger_name }}</strong>
                <span>{{ formatDateTime(record.visited_at ?? '') }}</span>
              </div>
              <p>{{ record.review }}</p>
              <a
                v-if="record.video"
                class="visit-video"
                :href="record.video.url"
                target="_blank"
                rel="noopener noreferrer"
              >
                <span class="visit-play">▶</span>
                <span>{{ record.video.title }}</span>
                <small>{{ videoDuration(record.video.duration_s) }}</small>
              </a>
            </article>
          </div>
          <div class="visit-actions">
            <button
              type="button"
              :class="{ active: store.userStatus === 'want_to_go' }"
              @click="store.setVisitStatus('want_to_go')"
            >
              <svg class="icon"><use href="#i-bookmark" /></svg>
              想去
            </button>
            <button
              type="button"
              :class="{ active: store.userStatus === 'visited' }"
              @click="store.setVisitStatus('visited')"
            >
              <svg class="icon"><use href="#i-check" /></svg>
              已去
            </button>
            <a
              v-if="store.visitRecords[0]?.video"
              class="visit-origin"
              :href="store.visitRecords[0].video.url"
              target="_blank"
              rel="noopener noreferrer"
            >
              去 B 站看原片
            </a>
          </div>
        </div>
      </div>
    </aside>
  </div>
</template>
