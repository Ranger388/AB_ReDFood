import { computed, reactive, ref } from 'vue'
import { defineStore } from 'pinia'
import type {
  FeedbackResponse,
  ItemType,
  MapState,
  RecipeItem,
  RecommendationResult,
  RestaurantItem,
  RouteMode,
  TraceEvent,
} from '@/api/types'
import {
  api,
  ApiClientError,
  streamChat,
  type RecommendPayload,
  type SseEvent,
} from '@/api/client'
import { mapPosition, routeEstimate } from '@/utils/display'
import { useUiStore } from '@/stores/ui'
import type { ChatMessage, Intent, ResultFilter, TraceStep } from '@/types'

let messageSeed = 0

function nextId(prefix: string): string {
  return `${prefix}_${crypto.randomUUID?.() ?? `${Date.now()}_${messageSeed}`}`
}

function asTraceStep(event: TraceEvent): TraceStep {
  return {
    ...event,
    name: event.label || event.agent,
    state: event.status,
  }
}

export const useRecommendationStore = defineStore('recommendation', () => {
  const ui = useUiStore()

  const busy = ref(false)
  const lastQuery = ref('')
  const intent = ref<Intent>('both')
  const filter = ref<ResultFilter>('all')
  const selectedRestaurant = ref<string | null>(null)
  const routeMode = ref<RouteMode>('walking')
  const routeVisible = ref(false)
  const traceCollapsed = ref(false)
  const trace = ref<TraceStep[]>([])
  const traceState = ref('待命')
  const hasResults = ref(false)
  const messages = ref<ChatMessage[]>([])
  const introVisible = ref(true)
  const recipes = ref<RecipeItem[]>([])
  const restaurants = ref<RestaurantItem[]>([])
  const result = ref<RecommendationResult | null>(null)
  const sessionId = ref('')
  const conversationId = ref('')
  const mapState = ref<MapState | null>(null)
  const errorMessage = ref('')
  const degradedDismissed = ref(false)
  const saved = reactive(new Set<string>())
  const rejected = reactive(new Set<string>())
  let liveMessageId: string | null = null

  const degraded = computed(() => result.value?.degraded ?? false)
  const degradedText = computed(() => {
    const reasons = result.value?.degraded_reasons ?? []
    if (reasons.length) return reasons.map((reason) => reason.message).join('；')
    return '部分外部服务不可用，结果可能不是最新。'
  })
  const recipeCount = computed(() => (hasResults.value ? recipes.value.length : 0))
  const restaurantCount = computed(() => (hasResults.value ? restaurants.value.length : 0))
  const totalCount = computed(() => recipeCount.value + restaurantCount.value)
  const showRecipeGroup = computed(
    () => recipes.value.length > 0 && filter.value !== 'restaurant',
  )
  const showRestaurantGroup = computed(
    () => restaurants.value.length > 0 && filter.value !== 'recipe',
  )
  const selectedItem = computed(
    () => restaurants.value.find((item) => item.id === selectedRestaurant.value) ?? null,
  )
  const routeText = computed(() =>
    selectedItem.value ? routeEstimate(selectedItem.value, routeMode.value).text : '',
  )

  function pushMessage(role: ChatMessage['role'], text: string): string {
    messageSeed += 1
    const id = `m-${messageSeed}`
    messages.value.push({ id, role, text })
    return id
  }

  function updateLiveText(text: string) {
    if (!liveMessageId) {
      liveMessageId = pushMessage('assistant', text)
      return
    }
    const message = messages.value.find((item) => item.id === liveMessageId)
    if (message) message.text = text
  }

  function finishLiveText(text: string) {
    if (liveMessageId) {
      const message = messages.value.find((item) => item.id === liveMessageId)
      if (message) message.text = text
      liveMessageId = null
    } else {
      pushMessage('assistant', text)
    }
  }

  function upsertTrace(event: TraceEvent) {
    const index = trace.value.findIndex((item) => item.agent === event.agent)
    const step = asTraceStep(event)
    if (index >= 0) {
      trace.value[index] = step
    } else {
      trace.value.push(step)
    }
  }

  function applyTrace(events: TraceEvent[]) {
    trace.value = events.map(asTraceStep)
  }

  function applyResult(next: RecommendationResult, options: { replaceTrace?: boolean } = {}) {
    result.value = next
    intent.value = next.intent
    recipes.value = next.recipes
    restaurants.value = next.restaurants
    sessionId.value = next.session_id
    conversationId.value = next.conversation_id
    mapState.value = next.map_state
    hasResults.value = true
    errorMessage.value = ''
    degradedDismissed.value = false
    if (options.replaceTrace !== false) applyTrace(next.trace)
    finishLiveText(next.decision_summary)
  }

  function handleStreamEvent(event: SseEvent) {
    const data = event.data
    if (event.event === 'session') {
      if (typeof data.session_id === 'string') sessionId.value = data.session_id
      if (typeof data.conversation_id === 'string') conversationId.value = data.conversation_id
      traceState.value = '已建立会话'
      return
    }
    if (event.event === 'agent_status') {
      if (typeof data.agent === 'string' && typeof data.label === 'string') {
        upsertTrace({
          agent: data.agent,
          label: data.label,
          status: (data.status as TraceEvent['status']) ?? 'running',
          detail: typeof data.detail === 'string' ? data.detail : '',
          started_at: typeof data.started_at === 'string' ? data.started_at : null,
          ended_at: typeof data.ended_at === 'string' ? data.ended_at : null,
          duration_ms: typeof data.duration_ms === 'number' ? data.duration_ms : null,
        })
      }
      return
    }
    if (event.event === 'intent') {
      if (data.intent === 'recipe' || data.intent === 'restaurant' || data.intent === 'both') {
        intent.value = data.intent
      }
      traceState.value = `意图 ${String(data.intent ?? '')} · ${String(data.confidence ?? '')}`
      return
    }
    if (event.event === 'token') {
      if (typeof data.text === 'string') {
        const current = liveMessageId
          ? messages.value.find((item) => item.id === liveMessageId)?.text ?? ''
          : ''
        updateLiveText(current + data.text)
      }
      return
    }
    if (event.event === 'result') {
      applyResult(data as unknown as RecommendationResult)
      const timings = data.timings as Record<string, number> | undefined
      traceState.value = `完成 · ${timings?.total_ms ?? 0}ms`
      return
    }
    if (event.event === 'error') {
      const message = typeof data.message === 'string' ? data.message : '推荐服务返回错误'
      errorMessage.value = message
      ui.toast(message)
    }
  }

  async function run(
    query: string,
    options: { addUser?: boolean } = {},
  ): Promise<void> {
    const cleanQuery = query.trim()
    if (!cleanQuery || busy.value) return

    busy.value = true
    lastQuery.value = cleanQuery
    filter.value = 'all'
    selectedRestaurant.value = null
    routeMode.value = 'walking'
    routeVisible.value = false
    introVisible.value = false
    hasResults.value = false
    recipes.value = []
    restaurants.value = []
    result.value = null
    mapState.value = null
    errorMessage.value = ''
    degradedDismissed.value = false
    liveMessageId = null
    trace.value = []
    traceState.value = '连接中'

    if (options.addUser !== false) pushMessage('user', cleanQuery)
    else ui.toast('已按新的画像与健康约束重新排序')

    const payload: RecommendPayload = {
      query: cleanQuery,
      conversation_id: conversationId.value || null,
      client_request_id: nextId('client'),
      client_context: {
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
        local_time: new Date().toISOString(),
      },
    }

    try {
      await streamChat(payload, {
        onEvent: handleStreamEvent,
      })
      if (!result.value) {
        throw new ApiClientError('STREAM_INCOMPLETE', '流式响应未返回推荐结果')
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : '推荐服务暂不可用'
      ui.toast(`${message}，正在切换非流式推荐`)
      try {
        const fallback = await api.recommend(payload)
        applyResult(fallback)
      } catch (fallbackError) {
        const reason = fallbackError instanceof Error ? fallbackError.message : '推荐服务暂不可用'
        errorMessage.value = reason
        traceState.value = '请求失败'
        finishLiveText('暂时没有拿到推荐结果，请稍后重试。')
        ui.toast(reason)
      }
    } finally {
      busy.value = false
    }
  }

  function itemTypeOf(id: string): ItemType | null {
    if (recipes.value.some((item) => item.id === id)) return 'recipe'
    if (restaurants.value.some((item) => item.id === id)) return 'restaurant'
    return null
  }

  async function sendFeedback(
    id: string,
    action: 'click' | 'save' | 'unsave' | 'reject' | 'unreject',
  ): Promise<FeedbackResponse | null> {
    const itemType = itemTypeOf(id)
    if (!itemType) return null
    try {
      return await api.feedback({
        idempotency_key: nextId('fb'),
        session_id: sessionId.value || null,
        item_type: itemType,
        item_id: id,
        action,
        context: { rank: [...recipes.value, ...restaurants.value].findIndex((item) => item.id === id) + 1 },
      })
    } catch (error) {
      const message = error instanceof ApiClientError ? error.message : '反馈提交失败'
      ui.toast(message)
      return null
    }
  }

  async function toggleSave(id: string): Promise<void> {
    const wasSaved = saved.has(id)
    const action = wasSaved ? 'unsave' : 'save'
    if (wasSaved) saved.delete(id)
    else {
      saved.add(id)
      rejected.delete(id)
    }
    const response = await sendFeedback(id, action)
    if (!response) {
      if (wasSaved) saved.add(id)
      else saved.delete(id)
      return
    }
    ui.toast(wasSaved ? '已取消收藏' : '已收藏，下次会提高同类偏好的权重')
  }

  async function toggleReject(id: string): Promise<void> {
    const wasRejected = rejected.has(id)
    const action = wasRejected ? 'unreject' : 'reject'
    if (wasRejected) rejected.delete(id)
    else {
      rejected.add(id)
      saved.delete(id)
    }
    const response = await sendFeedback(id, action)
    if (!response) {
      if (wasRejected) rejected.add(id)
      else rejected.delete(id)
      return
    }
    ui.toast(wasRejected ? '已取消否决' : '已记录否决，下一次会降低同类结果的权重')
  }

  function recordClick(id: string) {
    void sendFeedback(id, 'click')
  }

  function setFilter(next: ResultFilter) {
    if (next === 'recipe' && !recipes.value.length) {
      ui.toast('当前需求没有食谱结果')
      return
    }
    if (next === 'restaurant' && !restaurants.value.length) {
      ui.toast('当前需求没有餐馆结果')
      return
    }
    filter.value = next
  }

  function selectRestaurant(id: string | null) {
    selectedRestaurant.value = id
    if (id) routeVisible.value = false
  }

  function showRoute(id?: string) {
    if (!restaurants.value.length) {
      ui.toast('当前没有可生成路线的餐馆')
      return
    }
    const target = id ?? selectedRestaurant.value ?? restaurants.value[0]?.id ?? null
    if (!target) return
    const item = restaurants.value.find((entry) => entry.id === target)
    if (!item) return
    selectedRestaurant.value = target
    routeVisible.value = true
    const modeText = { walking: '步行', driving: '驾车', transit: '公交' }[routeMode.value]
    ui.toast(`已生成前往「${item.title}」的${modeText}演示路线`)
  }

  function setRouteMode(mode: RouteMode) {
    routeMode.value = mode
    if (selectedRestaurant.value) routeVisible.value = true
  }

  function dismissDegraded() {
    degradedDismissed.value = true
  }

  function resetChat() {
    lastQuery.value = ''
    intent.value = 'both'
    filter.value = 'all'
    saved.clear()
    rejected.clear()
    selectedRestaurant.value = null
    routeVisible.value = false
    routeMode.value = 'walking'
    messages.value = []
    introVisible.value = true
    hasResults.value = false
    recipes.value = []
    restaurants.value = []
    result.value = null
    sessionId.value = ''
    conversationId.value = ''
    mapState.value = null
    trace.value = []
    traceState.value = '待命'
    errorMessage.value = ''
    degradedDismissed.value = false
    liveMessageId = null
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
    degradedText,
    degradedDismissed,
    routeMode,
    routeVisible,
    routeText,
    traceCollapsed,
    trace,
    traceState,
    hasResults,
    messages,
    introVisible,
    recipes,
    restaurants,
    result,
    sessionId,
    conversationId,
    mapState,
    errorMessage,
    recipeCount,
    restaurantCount,
    totalCount,
    showRecipeGroup,
    showRestaurantGroup,
    mapPosition,
    isSaved(id: string) {
      return saved.has(id)
    },
    isRejected(id: string) {
      return rejected.has(id)
    },
    run,
    toggleSave,
    toggleReject,
    recordClick,
    setFilter,
    selectRestaurant,
    showRoute,
    setRouteMode,
    dismissDegraded,
    resetChat,
  }
})
