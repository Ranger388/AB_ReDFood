import type {
  RecipeItem,
  RecommendationResult,
  RestaurantItem,
  SessionDetail,
  SessionSummary,
} from '@/api/types'

export function makeRecipe(overrides: Partial<RecipeItem> = {}): RecipeItem {
  return {
    id: 'recipe-1',
    type: 'recipe',
    title: '低脂麻婆豆腐',
    summary: '少油版川味家常菜',
    cuisine: '川菜',
    difficulty: 'easy',
    cook_time_min: 25,
    servings: 2,
    image_url: null,
    tags: ['低脂', '川菜'],
    score: 0.82,
    score_breakdown: {
      semantic: 0.8,
      profile_match: 0.9,
      health_fit: 0.85,
      time_fit: 0.9,
      quality: 0.7,
    },
    reason: '符合 30 分钟内完成和低脂目标。',
    evidence: [{ source: 'recipe_seed', label: '种子食谱', ref: 'recipe:1', url: null }],
    ingredients: [
      { name: '嫩豆腐', amount: 300, unit: 'g', optional: false, allergens: [] },
    ],
    steps: [{ order: 1, text: '豆腐切块焯水。', duration_min: 3 }],
    nutrition: {
      kcal: 260,
      protein_g: 18,
      fat_g: 9,
      carb_g: 12,
      fiber_g: 3,
      sugar_g: 2,
      sodium_mg: 480,
      purine_mg: null,
    },
    constraint_check: {
      passed: true,
      hard_constraints_applied: [],
      excluded_ingredients: [],
    },
    disclaimer: '仅作饮食参考',
    is_demo: true,
    data_freshness: { source_updated_at: null, is_cached: false },
    ...overrides,
  }
}

export function makeRestaurant(overrides: Partial<RestaurantItem> = {}): RestaurantItem {
  return {
    id: 'rest-1',
    type: 'restaurant',
    title: '巷里川菜',
    amap_poi_id: 'B0DEMO0001',
    category: '川菜',
    address: '杭州市滨江区示例路 1 号',
    city: '杭州',
    phone: '0571-88000001',
    location: { lat: 30.2114, lng: 120.2115, coord_system: 'gcj02', source: 'poi' },
    rating: 4.2,
    avg_cost: 78,
    price_level: 'medium',
    business_status: 'open',
    business_hours: [{ days: 'mon-sun', open: '11:00', close: '22:00' }],
    distance_m: 333,
    tags: ['川菜', '四人桌'],
    image_url: null,
    score: 0.76,
    score_breakdown: {
      semantic: 0.7,
      profile_match: 0.8,
      quality: 0.8,
      proximity: 0.9,
      context_fit: 0.8,
      freshness: 0.95,
    },
    reason: '距你约 333 米，当前营业中。',
    evidence: [{ source: 'restaurant_seed', label: '种子餐馆', ref: 'poi:1', url: null }],
    route_summary: {},
    content_links: [],
    is_demo: true,
    data_freshness: { source_updated_at: null, is_cached: false },
    ...overrides,
  }
}

export function makeResult(
  overrides: Partial<RecommendationResult> = {},
): RecommendationResult {
  return {
    session_id: 'session-1',
    request_id: 'request-1',
    conversation_id: 'conversation-1',
    intent: 'both',
    confidence: 0.9,
    decision_summary: '优先在家做低脂川菜，附近餐馆作为备选。',
    location_fallback: false,
    degraded: false,
    degraded_reasons: [],
    partial_errors: [],
    constraints_applied: [],
    timings: { total_ms: 1200 },
    recipes: [makeRecipe()],
    restaurants: [makeRestaurant()],
    trace: [
      {
        agent: 'supervisor',
        label: 'Supervisor',
        status: 'done',
        detail: '完成意图路由',
        duration_ms: 120,
      },
    ],
    map_state: {
      provider: 'mock',
      available: true,
      key_present: false,
      reason: null,
    },
    generated_at: '2026-12-08T10:00:00Z',
    ...overrides,
  }
}

export function makeSessionSummary(overrides: Partial<SessionSummary> = {}): SessionSummary {
  return {
    id: 'session-1',
    title: '今晚低脂川菜',
    query: '今晚想在家做个 30 分钟以内的低脂川菜',
    intent: 'recipe',
    result_count: 3,
    degraded: false,
    created_at: '2026-12-08T10:00:00Z',
    latency_ms: 860,
    ...overrides,
  }
}

export function makeSessionDetail(
  overrides: Partial<SessionDetail> = {},
): SessionDetail {
  return {
    session: makeSessionSummary(),
    messages: [
      {
        id: 'msg-1',
        role: 'user',
        content: '今晚想在家做个 30 分钟以内的低脂川菜',
        created_at: '2026-12-08T10:00:00Z',
      },
    ],
    result: makeResult(),
    feedback: [],
    snapshot_version: 'v1',
    ...overrides,
  }
}
