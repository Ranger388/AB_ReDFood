<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import ResultCard from '@/components/ResultCard.vue'
import ProfileForm from '@/components/ProfileForm.vue'
import { quickPrompts, recipes, restaurants } from '@/data/mock'
import { useRecommendationStore } from '@/stores/recommendation'
import { useProfileStore } from '@/stores/profile'
import { useUiStore } from '@/stores/ui'
import type { FoodItem, ResultFilter, RouteMode } from '@/types'

const store = useRecommendationStore()
const profile = useProfileStore()
const ui = useUiStore()

const draft = ref('')
const chatScroll = ref<HTMLElement | null>(null)
const drawerOpen = ref(false)

const tabs: Array<{ key: ResultFilter; label: string; count: () => number }> = [
  { key: 'all', label: '全部', count: () => store.totalCount },
  { key: 'recipe', label: '在家做', count: () => store.recipeCount },
  { key: 'restaurant', label: '出去吃', count: () => store.restaurantCount },
]

const routeModes: Array<{ key: RouteMode; label: string }> = [
  { key: 'walk', label: '步行' },
  { key: 'drive', label: '驾车' },
  { key: 'transit', label: '公交' },
]

const showLoading = computed(() => store.busy && !store.hasResults)
const mapSource = computed(() => {
  if (store.degraded) return store.routeVisible ? '24h 缓存 · 降级路线' : '24h 缓存 · 降级'
  return store.routeVisible ? '高德路线 · 演示' : '缓存 + 高德 POI'
})
const routeTitle = computed(() =>
  store.selectedItem ? `星光大道 → ${store.selectedItem.title}` : '星光大道 → 目的地',
)

function scrollChatToBottom() {
  nextTick(() => {
    const node = chatScroll.value
    if (!node) return
    node.scrollTop = node.scrollHeight
  })
}

watch(() => store.messages.length, scrollChatToBottom)

function send() {
  const query = draft.value
  draft.value = ''
  void store.run(query)
}

function runQuick(query: string) {
  void store.run(query)
}

function onComposerKeydown(event: KeyboardEvent) {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    send()
  }
}

function itemOf(id: string): FoodItem | undefined {
  return recipes.find((item) => item.id === id) ?? restaurants.find((item) => item.id === id)
}

function onSave(id: string) {
  store.toggleSave(id)
}

function onReject(id: string) {
  store.toggleReject(id)
}

function onDetail(id: string) {
  const item = itemOf(id)
  if (!item) return
  if (item.type === 'recipe') {
    ui.toast(`食材：${item.ingredients}。做法：${item.steps}`)
  } else {
    ui.toast(`${item.title} · ${item.address} · 营业时间 ${item.hours}`)
  }
}

function onSelect(id: string) {
  const item = itemOf(id)
  if (!item) return
  if (item.type === 'restaurant') {
    store.selectRestaurant(id)
  } else {
    ui.toast('已选中这道食谱，点击查看详情可以看到食材和做法')
  }
}

function applyProfile() {
  drawerOpen.value = false
  if (!store.lastQuery) {
    ui.toast(
      profile.enabledConstraints.length
        ? `画像已保存：${profile.enabledConstraints.join('、')}`
        : '画像已保存：暂无健康约束',
    )
    return
  }
  void store.run(store.lastQuery, { addUser: false })
}

function onEscape(event: KeyboardEvent) {
  if (event.key === 'Escape') drawerOpen.value = false
}

onMounted(() => document.addEventListener('keydown', onEscape))
onUnmounted(() => document.removeEventListener('keydown', onEscape))
</script>

<template>
  <div class="content-grid">
    <section class="chat-panel">
      <div class="panel-head">
        <div>
          <span class="section-kicker">对话</span>
          <h2>描述你的场景</h2>
        </div>
        <button class="icon-btn" type="button" title="新会话" @click="store.resetChat()">
          <svg class="icon"><use href="#i-plus" /></svg>
        </button>
      </div>

      <div ref="chatScroll" class="chat-scroll">
        <div v-if="store.introVisible" class="intro">
          <div class="intro-mark">
            <svg class="icon"><use href="#i-sparkles" /></svg>
          </div>
          <h3>先说一句你现在的想法</h3>
          <p>我会先判断你要做饭还是探店，再把口味、预算、健康约束和位置一起纳入排序。</p>

          <div class="quick-grid">
            <button
              v-for="prompt in quickPrompts"
              :key="prompt.query"
              class="quick-card"
              type="button"
              @click="runQuick(prompt.query)"
            >
              <span class="quick-icon">
                <svg class="icon"><use :href="prompt.icon" /></svg>
              </span>
              <span>
                <strong>{{ prompt.title }}</strong>
                <small>{{ prompt.sub }}</small>
              </span>
            </button>
          </div>
        </div>

        <div v-else class="message-list">
          <div v-for="message in store.messages" :key="message.id" class="message" :class="message.role">
            <div v-if="message.role === 'assistant'" class="message-avatar">食</div>
            <div class="message-bubble">{{ message.text }}</div>
            <div v-if="message.role === 'user'" class="message-avatar">林</div>
          </div>
        </div>
      </div>

      <div class="composer">
        <div class="composer-box">
          <textarea
            v-model="draft"
            rows="2"
            placeholder="例如：附近人均 80，四个人聚餐，不要太辣"
            @keydown="onComposerKeydown"
          ></textarea>
          <div class="composer-foot">
            <div class="composer-tools">
              <button class="tool-btn" type="button" @click="ui.toast('当前定位：滨江 · 星光大道。定位失败时会回退到城市中心。')">
                <svg class="icon"><use href="#i-pin" /></svg>
                定位
              </button>
              <button class="tool-btn" type="button" @click="drawerOpen = true">
                <svg class="icon"><use href="#i-leaf" /></svg>
                健康约束
              </button>
            </div>
            <button class="send-btn" type="button" :disabled="store.busy" @click="send">
              <span>发送</span>
              <svg class="icon"><use href="#i-arrow-up" /></svg>
            </button>
          </div>
        </div>
        <div class="composer-hint">
          <span>Enter 发送</span>
          <span>Shift + Enter 换行</span>
          <span>结果仅作饮食参考</span>
        </div>
      </div>
    </section>

    <section class="result-panel">
      <div class="result-head">
        <div class="result-title">
          <span class="section-kicker">推荐</span>
          <h2>给你的选择</h2>
        </div>
        <div class="result-tools">
          <div class="tabs" role="tablist" aria-label="结果筛选">
            <button
              v-for="tab in tabs"
              :key="tab.key"
              class="tab"
              :class="{ active: store.filter === tab.key }"
              type="button"
              role="tab"
              :aria-selected="store.filter === tab.key"
              @click="store.setFilter(tab.key)"
            >
              {{ tab.label }} <span>{{ tab.count() }}</span>
            </button>
          </div>
          <button
            class="icon-btn"
            type="button"
            title="显示或隐藏 Agent 轨迹"
            @click="store.traceCollapsed = !store.traceCollapsed"
          >
            <svg class="icon"><use href="#i-menu" /></svg>
          </button>
        </div>
      </div>

      <div class="agent-trace" :class="{ 'is-collapsed': store.traceCollapsed }">
        <div class="trace-head">
          <div class="trace-title"><span class="live-dot"></span> 多 Agent 协作</div>
          <span class="trace-state">{{ store.traceState }}</span>
          <button class="text-btn" type="button" @click="store.toggleDegraded()">
            {{ store.degraded ? '恢复服务' : '模拟降级' }}
          </button>
        </div>
        <div class="trace-steps">
          <div v-if="!store.trace.length" class="trace-placeholder">
            提交需求后，这里会显示每个 Agent 的执行状态。
          </div>
          <div
            v-for="(step, index) in store.trace"
            :key="step.name"
            class="trace-step"
            :class="step.state"
          >
            <span class="step-icon">{{ step.state === 'done' ? '✓' : index + 1 }}</span>
            <strong>{{ step.name }}</strong>
            <span>{{ step.detail }}</span>
          </div>
        </div>
      </div>

      <div v-if="store.degraded" class="degraded-banner">
        <svg class="icon"><use href="#i-alert" /></svg>
        <span><strong>高德服务超时</strong> 已切换到 24 小时缓存，营业状态可能不是最新。</span>
        <button class="icon-btn" type="button" title="关闭提示" @click="store.dismissDegraded()">
          <svg class="icon"><use href="#i-x" /></svg>
        </button>
      </div>

      <div class="result-scroll">
        <div v-if="showLoading" class="empty-state">
          <div class="empty-illustration is-loading">
            <svg class="icon"><use href="#i-sparkles" /></svg>
          </div>
          <h3>正在理解你的需求</h3>
          <p>Supervisor 正在拆解场景，健康硬约束会先于排序执行。</p>
        </div>

        <div v-else-if="!store.hasResults" class="empty-state">
          <div class="empty-illustration">
            <svg class="icon"><use href="#i-utensils" /></svg>
          </div>
          <h3>还没有推荐结果</h3>
          <p>从一个真实场景开始。你可以直接输入，也可以点左侧的快捷问题。</p>
          <div class="empty-signals">
            <span>意图路由</span>
            <span>画像匹配</span>
            <span>健康过滤</span>
            <span>位置排序</span>
          </div>
        </div>

        <template v-else>
          <section v-if="store.showRecipeGroup" class="result-group">
            <div class="group-head">
              <h3>在家做</h3>
              <span>{{ recipes.length }} 条食谱 · 已按时间与健康目标排序</span>
            </div>
            <div class="recipe-grid">
              <ResultCard
                v-for="item in recipes"
                :key="item.id"
                :item="item"
                :saved="store.isSaved(item.id)"
                :rejected="store.isRejected(item.id)"
                :selected="store.selectedRestaurant === item.id"
                @save="onSave"
                @reject="onReject"
                @detail="onDetail"
                @select="onSelect"
              />
            </div>
          </section>

          <section v-if="store.showRestaurantGroup" class="result-group">
            <div class="group-head">
              <h3>出去吃</h3>
              <span>{{ restaurants.length }} 家餐馆 · 3 km 内 · 已过滤打烊</span>
            </div>
            <div class="restaurant-list">
              <ResultCard
                v-for="item in restaurants"
                :key="item.id"
                :item="item"
                :saved="store.isSaved(item.id)"
                :rejected="store.isRejected(item.id)"
                :selected="store.selectedRestaurant === item.id"
                @save="onSave"
                @reject="onReject"
                @detail="onDetail"
                @select="onSelect"
              />
            </div>
          </section>
        </template>

        <section v-if="store.hasResults && store.showRestaurantGroup" class="map-section">
          <div class="map-head">
            <div>
              <span class="section-kicker">位置</span>
              <h3>周边餐馆</h3>
            </div>
            <div class="map-actions">
              <span class="map-source">{{ mapSource }}</span>
              <RouterLink class="tool-btn" to="/map">
                <svg class="icon"><use href="#i-map" /></svg>
                全图
              </RouterLink>
              <button class="tool-btn" type="button" @click="store.showRoute()">
                <svg class="icon"><use href="#i-route" /></svg>
                路线
              </button>
            </div>
          </div>

          <div class="map-canvas" @click.self="store.selectRestaurant(null)">
            <div class="map-grid" @click="store.selectRestaurant(null)"></div>
            <div class="map-road road-a"></div>
            <div class="map-road road-b"></div>
            <div class="map-road road-c"></div>
            <span class="map-label label-a">星光大道</span>
            <span class="map-label label-b">滨江公园</span>
            <span class="map-label label-c">江南里</span>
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

            <div v-if="store.selectedItem" class="map-popup" @click.stop>
              <strong>{{ store.selectedItem.title }}</strong>
              <span>{{ store.selectedItem.meta.slice(1).join(' · ') }}</span>
              <button type="button" @click="store.showRoute(store.selectedItem.id)">查看路线</button>
            </div>
          </div>

          <div v-if="store.routeVisible && store.selectedItem" class="route-bar">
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
        </section>
      </div>
    </section>
  </div>

  <div class="scrim" :class="{ visible: drawerOpen }" @click="drawerOpen = false"></div>
  <aside class="drawer" :class="{ open: drawerOpen }" :aria-hidden="!drawerOpen">
    <div class="drawer-head">
      <div>
        <span class="section-kicker">个人资料</span>
        <h2>我的画像</h2>
      </div>
      <button class="icon-btn" type="button" title="关闭" @click="drawerOpen = false">
        <svg class="icon"><use href="#i-x" /></svg>
      </button>
    </div>
    <div class="drawer-body">
      <ProfileForm />
    </div>
    <div class="drawer-foot">
      <button class="secondary-btn" type="button" @click="drawerOpen = false">稍后再说</button>
      <button class="primary-btn" type="button" @click="applyProfile">应用并重新排序</button>
    </div>
  </aside>
</template>
