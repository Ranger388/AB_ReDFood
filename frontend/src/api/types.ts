export type Intent = 'recipe' | 'restaurant' | 'both'

export type ItemType = 'recipe' | 'restaurant'

export type ResultFilter = 'all' | ItemType

export type AgentStatus = 'pending' | 'running' | 'done' | 'error' | 'skipped'

export type RouteMode = 'walking' | 'driving' | 'transit'

export type BusinessStatus = 'open' | 'closed' | 'unknown'

export type SpiceLevel = 'none' | 'mild' | 'medium' | 'hot'

export type ConstraintType = 'allergy' | 'condition' | 'goal' | 'avoidance'

export type ConstraintSeverity = 'hard' | 'soft' | 'goal'

export interface GeoPoint {
  lat: number
  lng: number
  coord_system: string
  source: string
  accuracy_m?: number
}

export interface UserProfile {
  id: string
  nickname: string
  city: string
  location: GeoPoint
  budget_per_person: number | null
  budget_level: 'low' | 'medium' | 'high'
  spice_level: SpiceLevel
  cuisines: string[]
  cooking_skill: 'beginner' | 'intermediate' | 'advanced'
  household_size: number
  default_radius_m: number
  health_goals: string[]
  created_at: string
  updated_at: string
}

export interface HealthConstraint {
  id: string
  code: string
  name: string
  type: ConstraintType
  severity: ConstraintSeverity
  active: boolean
  source: string
  note: string
  created_at: string
  updated_at: string
}

export interface Evidence {
  source: string
  label: string
  ref: string
  url: string | null
}

export interface RecipeIngredient {
  name: string
  amount: number | null
  amount_text?: string
  unit: string
  optional: boolean
  allergens: string[]
}

export interface RecipeStep {
  order: number
  text: string
  duration_min?: number | null
}

export interface RecipeNutrition {
  kcal: number | null
  protein_g: number | null
  fat_g: number | null
  carb_g: number | null
  fiber_g: number | null
  sugar_g: number | null
  sodium_mg: number | null
  purine_mg: number | null
}

export interface RecipeScoreBreakdown {
  semantic: number
  profile_match: number
  health_fit: number
  time_fit: number
  quality: number
}

export interface RestaurantScoreBreakdown {
  semantic: number
  profile_match: number
  quality: number
  proximity: number
  context_fit: number
  freshness: number
}

export interface BusinessHours {
  days: string
  open: string
  close: string
}

export interface ContentLink {
  platform: string
  title: string
  summary: string
  cover_url: string | null
  url: string
  fetched_at: string | null
}

export type VisitStatus = 'none' | 'want_to_go' | 'visited' | 'favorite'

export interface VisitVideo {
  platform: string
  title: string
  url: string
  cover_url: string | null
  published_at: string | null
  duration_s: number | null
}

export interface VisitRecord {
  id: string
  restaurant_id: string
  status: 'visited'
  blogger_name: string
  visited_at: string | null
  rating: number | null
  review: string
  video: VisitVideo | null
}

export interface RestaurantDetail {
  item: RestaurantItem
  content_links: ContentLink[]
  visit_records: VisitRecord[]
  user_status: VisitStatus
}

export interface RouteStep {
  instruction: string
  distance_m: number
  duration_s: number
}

export interface RoutePlan {
  route_id: string | null
  mode: RouteMode
  distance_m: number | null
  duration_s: number | null
  polyline: string | null
  steps: RouteStep[]
  source: string
  degraded: boolean
  error?: { code: string; message: string }
}

export interface DataFreshness {
  source_updated_at: string | null
  is_cached: boolean
}

export interface RecipeItem {
  id: string
  type: 'recipe'
  title: string
  summary: string
  cuisine: string
  difficulty: string
  cook_time_min: number
  servings: number
  image_url: string | null
  tags: string[]
  score: number
  score_breakdown: RecipeScoreBreakdown
  reason: string
  evidence: Evidence[]
  ingredients: RecipeIngredient[]
  steps: RecipeStep[]
  nutrition: RecipeNutrition
  constraint_check: {
    passed: boolean
    hard_constraints_applied: string[]
    excluded_ingredients: string[]
  }
  disclaimer: string
  is_demo: boolean
  data_freshness: DataFreshness
}

export interface RouteSummary {
  distance_m: number
  duration_s: number
}

export interface RestaurantItem {
  id: string
  type: 'restaurant'
  title: string
  amap_poi_id: string
  category: string
  address: string
  city: string
  phone: string
  location: GeoPoint
  rating: number | null
  avg_cost: number | null
  price_level: 'low' | 'medium' | 'high'
  business_status: BusinessStatus
  business_hours: BusinessHours[]
  distance_m: number
  tags: string[]
  image_url: string | null
  score: number
  score_breakdown: RestaurantScoreBreakdown
  reason: string
  evidence: Evidence[]
  route_summary: Partial<Record<RouteMode, RouteSummary>>
  content_links: ContentLink[]
  is_demo: boolean
  data_freshness: DataFreshness
}

export type FoodItem = RecipeItem | RestaurantItem

export interface TraceEvent {
  agent: string
  label: string
  status: AgentStatus
  detail: string
  started_at?: string | null
  ended_at?: string | null
  duration_ms: number | null
}

export interface DegradedReason {
  code: string
  provider: string
  message: string
  cache_age_s: number | null
}

export interface PartialError {
  code: string
  provider: string
  message: string
  recoverable: boolean
}

export interface MapState {
  provider: string
  available: boolean
  key_present: boolean
  reason: string | null
}

export interface RecommendationResult {
  session_id: string
  request_id: string
  conversation_id: string
  intent: Intent
  confidence: number
  decision_summary: string
  location_fallback: boolean
  degraded: boolean
  degraded_reasons: DegradedReason[]
  partial_errors: PartialError[]
  constraints_applied: string[]
  timings: Record<string, number>
  recipes: RecipeItem[]
  restaurants: RestaurantItem[]
  trace: TraceEvent[]
  map_state: MapState
  generated_at: string
}

export interface SessionSummary {
  id: string
  title: string
  query: string
  intent: Intent
  result_count: number
  degraded: boolean
  created_at: string
  latency_ms: number
}

export interface SessionMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  created_at: string
}

export interface SessionFeedback {
  id: string
  item_type: ItemType
  item_id: string
  action: string
  rating: number | null
  created_at: string
}

export interface SessionDetail {
  session: SessionSummary
  messages: SessionMessage[]
  result: RecommendationResult
  feedback: SessionFeedback[]
  snapshot_version: string
}

export interface FeedbackRequest {
  idempotency_key?: string
  session_id?: string | null
  item_type: ItemType
  item_id: string
  action: 'click' | 'save' | 'unsave' | 'reject' | 'unreject' | 'rate'
  rating?: number | null
  reason?: string
  context?: Record<string, unknown>
}

export interface FeedbackResponse {
  interaction_id: string
  accepted: boolean
  idempotent_replay: boolean
  created_at: string
}

export interface PageResponse<T> {
  items: T[]
  page: number
  page_size: number
  total: number
  has_next: boolean
}

export interface ApiErrorPayload {
  code: string
  message: string
  detail: unknown
  request_id?: string
}
