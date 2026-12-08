import { computed, reactive, ref } from 'vue'
import { defineStore } from 'pinia'
import { useUiStore } from '@/stores/ui'
import { assistantSummary, buildTrace, detectIntent, recipes, restaurants } from '@/data/mock'
import type { ChatMessage, Intent, ResultFilter, RouteMode, TraceStep } from '@/types'

const delay = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms))

let messageSeed = 0

export const useRecommendationStore = defineStore('recommendation', () => {
  const ui = useUiStore()

  const busy = ref(false)
  const lastQuery = ref('')
  const intent = ref<Intent>('both')
  const filter = ref<ResultFilter>('all')
  const selectedRestaurant = ref<string | null>(null)
  const degraded = ref(false)
  const routeMode = ref<RouteMode>('walk')
  const routeVisible = ref(false)
  const traceCollapsed = ref(false)
  const trace = ref<TraceStep[]>([])
  const traceState = ref('待命')
  const hasResults = ref(false)
  const messages = ref<ChatMessage[]>([])
  const introVisible = ref(true)
  const saved = reactive(new Set<string>())
  const rejected = reactive(new Set<string>())

  const recipeCount = computed(() => {
    if (!hasResults.value || intent.value === 'restaurant') return 0
    return recipes.length
  })
  const restaurantCount = computed(() => {
    if (!hasResults.value || intent.value === 'recipe') return 0
    return restaurants.length
  })
  const totalCount = computed(() => recipeCount.value + restaurantCount.value)
  const showRecipeGroup = computed(
    () => intent.value !== 'restaurant' && filter.value !== 'restaurant',
  )
  const showRestaurantGroup = computed(
    () => intent.value !== 'recipe' && filter.value !== 'recipe',
  )
  const selectedItem = computed(
    () => restaurants.find((item) => item.id === selectedRestaurant.value) ?? null,
  )
  const routeText = computed(() => selectedItem.value?.route[routeMode.value] ?? '')

  function pushMessage(role: ChatMessage['role'], text: string) {
    messageSeed += 1
    messages.value.push({ id: `m-${messageSeed}`, role, text })
  }

  function isSaved(id: string) {
    return saved.has(id)
  }

  function isRejected(id: string) {
    return rejected.has(id)
  }

  async function run(query: string, options: { addUser?: boolean } = {}) {
    const cleanQuery = query.trim()
    if (!cleanQuery || busy.value) return

    busy.value = true
    lastQuery.value = cleanQuery
    intent.value = detectIntent(cleanQuery)
    filter.value = 'all'
    selectedRestaurant.value = null
    routeMode.value = 'walk'
    routeVisible.value = false
    introVisible.value = false
    hasResults.value = false

    pushMessage(
      options.addUser === false ? 'assistant' : 'user',
      options.addUser === false ? '已按新的画像与健康约束重新排序。' : cleanQuery,
    )

    trace.value = buildTrace(intent.value)
    traceState.value = '运行中'

    for (let index = 0; index < trace.value.length; index += 1) {
      const step = trace.value[index]
      if (!step) continue
      step.state = 'running'
      await delay(index === trace.value.length - 1 ? 420 : 220)
      step.state = 'done'
    }

    traceState.value = '完成 · 2.1s'
    hasResults.value = true
    pushMessage('assistant', assistantSummary[intent.value])
    busy.value = false
  }

  function toggleSave(id: string) {
    if (saved.has(id)) {
      saved.delete(id)
      ui.toast('已取消收藏')
      return
    }
    saved.add(id)
    rejected.delete(id)
    ui.toast('已收藏，下次会提高同类偏好的权重')
  }

  function toggleReject(id: string) {
    if (rejected.has(id)) {
      rejected.delete(id)
      ui.toast('已取消否决')
      return
    }
    rejected.add(id)
    saved.delete(id)
    ui.toast('已记录否决，下一次会降低同类结果的权重')
  }

  function setFilter(next: ResultFilter) {
    if (next === 'recipe' && intent.value === 'restaurant') {
      ui.toast('当前需求是餐馆场景，没有食谱结果')
      return
    }
    if (next === 'restaurant' && intent.value === 'recipe') {
      ui.toast('当前需求是在家做饭，没有餐馆结果')
      return
    }
    filter.value = next
  }

  function selectRestaurant(id: string | null) {
    selectedRestaurant.value = id
    if (id) routeVisible.value = false
  }

  function showRoute(id?: string) {
    if (intent.value === 'recipe') {
      ui.toast('食谱场景不生成到店路线')
      return
    }
    const target = id ?? selectedRestaurant.value ?? restaurants[0]?.id ?? null
    if (!target) return
    selectedRestaurant.value = target
    routeVisible.value = true
    const item = restaurants.find((entry) => entry.id === target)
    if (!item) return
    const modeText = routeMode.value === 'walk' ? '步行' : routeMode.value === 'drive' ? '驾车' : '公交'
    ui.toast(`已生成前往「${item.title}」的${modeText}路线`)
  }

  function setRouteMode(mode: RouteMode) {
    routeMode.value = mode
    if (selectedRestaurant.value) routeVisible.value = true
  }

  function toggleDegraded() {
    degraded.value = !degraded.value
    ui.toast(degraded.value ? '已模拟高德超时，系统切换到缓存数据' : '已恢复高德服务')
  }

  function dismissDegraded() {
    degraded.value = false
  }

  function resetChat() {
    lastQuery.value = ''
    intent.value = 'both'
    filter.value = 'all'
    saved.clear()
    rejected.clear()
    selectedRestaurant.value = null
    degraded.value = false
    routeVisible.value = false
    routeMode.value = 'walk'
    messages.value = []
    introVisible.value = true
    hasResults.value = false
    trace.value = []
    traceState.value = '待命'
    ui.toast('已开始新会话')
  }

  return {
    busy,
    lastQuery,
    intent,
    filter,
    selectedRestaurant,
    selectedItem,
    degraded,
    routeMode,
    routeVisible,
    routeText,
    traceCollapsed,
    trace,
    traceState,
    hasResults,
    messages,
    introVisible,
    recipeCount,
    restaurantCount,
    totalCount,
    showRecipeGroup,
    showRestaurantGroup,
    isSaved,
    isRejected,
    run,
    toggleSave,
    toggleReject,
    setFilter,
    selectRestaurant,
    showRoute,
    setRouteMode,
    toggleDegraded,
    dismissDegraded,
    resetChat,
  }
})
