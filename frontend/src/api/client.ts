import type {
  FeedbackRequest,
  FeedbackResponse,
  HealthConstraint,
  PageResponse,
  RecommendationResult,
  RestaurantDetail,
  RoutePlan,
  SessionDetail,
  SessionSummary,
  UserProfile,
  VisitRecord,
  VisitStatus,
} from '@/api/types'

const API_BASE = '/api/v1'
const DEMO_USER = import.meta.env.VITE_DEMO_USER || 'frontend-dev'

export class ApiClientError extends Error {
  readonly code: string
  readonly detail: unknown
  readonly requestId?: string
  readonly status: number

  constructor(
    code: string,
    message: string,
    options: { detail?: unknown; requestId?: string; status?: number } = {},
  ) {
    super(message)
    this.name = 'ApiClientError'
    this.code = code
    this.detail = options.detail ?? null
    this.requestId = options.requestId
    this.status = options.status ?? 0
  }
}

function headers(hasBody: boolean): HeadersInit {
  return {
    'X-Demo-User': DEMO_USER,
    ...(hasBody ? { 'Content-Type': 'application/json' } : {}),
  }
}

async function parseError(response: Response): Promise<ApiClientError> {
  let payload: Record<string, unknown> = {}
  try {
    payload = await response.json()
  } catch {
    payload = {}
  }
  return new ApiClientError(
    typeof payload.code === 'string' ? payload.code : 'HTTP_ERROR',
    typeof payload.message === 'string' ? payload.message : `请求失败（${response.status}）`,
    {
      detail: payload.detail,
      requestId: typeof payload.request_id === 'string' ? payload.request_id : undefined,
      status: response.status,
    },
  )
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...headers(Boolean(init.body)),
      ...(init.headers ?? {}),
    },
  })
  if (!response.ok) {
    throw await parseError(response)
  }
  if (response.status === 204) {
    return undefined as T
  }
  return response.json() as Promise<T>
}

export interface RecommendPayload {
  query: string
  conversation_id?: string | null
  client_request_id?: string
  location?: {
    lat: number
    lng: number
    coord_system?: string
    source?: string
  } | null
  client_context?: Record<string, unknown>
  options?: {
    max_recipes?: number
    max_restaurants?: number
    radius_m?: number
    include_content?: boolean
    force_refresh?: boolean
  }
}

export interface RoutePayload {
  session_id?: string | null
  origin: { lat: number; lng: number; coord_system?: string; source?: string }
  destination: {
    poi_id?: string
    location?: { lat: number; lng: number; coord_system?: string; source?: string }
    lat?: number
    lng?: number
  }
  mode: 'walking' | 'driving' | 'transit'
}

export interface SseEvent {
  event: string
  data: Record<string, unknown>
}

export interface StreamOptions {
  signal?: AbortSignal
  firstEventTimeoutMs?: number
  onEvent: (event: SseEvent) => void
}

export function parseSseFrame(frame: string): SseEvent | null {
  const lines = frame.replace(/\r\n/g, '\n').split('\n')
  let event = 'message'
  const dataLines: string[] = []
  for (const line of lines) {
    if (!line || line.startsWith(':')) continue
    if (line.startsWith('event:')) {
      event = line.slice(6).trim()
    } else if (line.startsWith('data:')) {
      dataLines.push(line.slice(5).trimStart())
    }
  }
  if (!dataLines.length) return null
  const raw = dataLines.join('\n')
  try {
    return { event, data: JSON.parse(raw) as Record<string, unknown> }
  } catch {
    throw new ApiClientError('INVALID_STREAM', '流式响应不是合法 JSON', {
      detail: raw,
    })
  }
}

export async function streamChat(
  payload: RecommendPayload,
  { signal, firstEventTimeoutMs = 30_000, onEvent }: StreamOptions,
): Promise<void> {
  const controller = new AbortController()
  let timedOut = false
  const timer = window.setTimeout(() => {
    timedOut = true
    controller.abort()
  }, firstEventTimeoutMs)
  const forwardAbort = () => controller.abort()
  signal?.addEventListener('abort', forwardAbort, { once: true })

  try {
    const response = await fetch(`${API_BASE}/chat/stream`, {
      method: 'POST',
      headers: {
        ...headers(true),
        Accept: 'text/event-stream',
      },
      body: JSON.stringify(payload),
      signal: controller.signal,
    })
    if (!response.ok) {
      throw await parseError(response)
    }
    if (!response.body) {
      throw new ApiClientError('STREAM_UNAVAILABLE', '浏览器未提供流式响应体')
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let receivedFirstEvent = false

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const frames = buffer.split(/\r?\n\r?\n/)
      buffer = frames.pop() ?? ''
      for (const frame of frames) {
        const parsed = parseSseFrame(frame)
        if (!parsed) continue
        if (!receivedFirstEvent) {
          receivedFirstEvent = true
          window.clearTimeout(timer)
        }
        onEvent(parsed)
      }
    }
    buffer += decoder.decode()
    if (buffer.trim()) {
      const parsed = parseSseFrame(buffer)
      if (parsed) {
        receivedFirstEvent = true
        window.clearTimeout(timer)
        onEvent(parsed)
      }
    }
    if (!receivedFirstEvent) {
      throw new ApiClientError('STREAM_TIMEOUT', '推荐服务没有返回任何流式事件')
    }
  } catch (error) {
    if (error instanceof ApiClientError) throw error
    if (timedOut) {
      throw new ApiClientError('STREAM_TIMEOUT', '推荐服务响应超时，请重试')
    }
    throw new ApiClientError('NETWORK_ERROR', '无法连接推荐服务', {
      detail: error instanceof Error ? error.message : String(error),
    })
  } finally {
    window.clearTimeout(timer)
    signal?.removeEventListener('abort', forwardAbort)
  }
}

export const api = {
  getProfile(): Promise<UserProfile> {
    return request<UserProfile>('/profile')
  },

  updateProfile(patch: Partial<UserProfile>): Promise<UserProfile> {
    return request<UserProfile>('/profile', {
      method: 'PATCH',
      body: JSON.stringify(patch),
    })
  },

  getConstraints(): Promise<{ items: HealthConstraint[] }> {
    return request<{ items: HealthConstraint[] }>('/profile/constraints')
  },

  createConstraint(
    payload: Pick<HealthConstraint, 'code' | 'name' | 'type' | 'severity' | 'active' | 'note'>,
  ): Promise<HealthConstraint> {
    return request<HealthConstraint>('/profile/constraints', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  updateConstraint(
    id: string,
    payload: Partial<Pick<HealthConstraint, 'name' | 'active' | 'note'>>,
  ): Promise<HealthConstraint> {
    return request<HealthConstraint>(`/profile/constraints/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
  },

  recommend(payload: RecommendPayload): Promise<RecommendationResult> {
    return request<RecommendationResult>('/recommend', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  feedback(payload: FeedbackRequest): Promise<FeedbackResponse> {
    return request<FeedbackResponse>('/feedback', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  listSessions(params: {
    page?: number
    page_size?: number
    intent?: string
    degraded?: boolean
    q?: string
  } = {}): Promise<PageResponse<SessionSummary>> {
    const query = new URLSearchParams()
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== '') query.set(key, String(value))
    }
    return request<PageResponse<SessionSummary>>(`/sessions?${query.toString()}`)
  },

  getSession(id: string): Promise<SessionDetail> {
    return request<SessionDetail>(`/sessions/${id}`)
  },

  getRestaurant(id: string): Promise<RestaurantDetail> {
    const numericId = id.replace(/^rest-/, '')
    return request<RestaurantDetail>(`/restaurants/${numericId}`)
  },

  getVisitRecords(id: string): Promise<{ items: VisitRecord[] }> {
    const numericId = id.replace(/^rest-/, '')
    return request<{ items: VisitRecord[] }>(`/restaurants/${numericId}/visit-records`)
  },

  updateRestaurantStatus(
    id: string,
    status: VisitStatus,
  ): Promise<{ restaurant_id: string; status: VisitStatus; updated_at: string }> {
    const numericId = id.replace(/^rest-/, '')
    return request(`/restaurants/${numericId}/status`, {
      method: 'PUT',
      body: JSON.stringify({ status }),
    })
  },

  planRoute(payload: RoutePayload): Promise<RoutePlan> {
    return request<RoutePlan>('/geo/route', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },
}
