export type {
  AgentStatus,
  ApiErrorPayload,
  BusinessHours,
  BusinessStatus,
  ConstraintSeverity,
  ConstraintType,
  ContentLink,
  DegradedReason,
  Evidence,
  FeedbackRequest,
  FeedbackResponse,
  FoodItem,
  GeoPoint,
  HealthConstraint,
  Intent,
  ItemType,
  MapState,
  PageResponse,
  PartialError,
  RecipeIngredient,
  RecipeItem,
  RecipeNutrition,
  RecipeScoreBreakdown,
  RestaurantItem,
  RestaurantScoreBreakdown,
  ResultFilter,
  RouteMode,
  RouteSummary,
  SessionDetail,
  SessionFeedback,
  SessionMessage,
  SessionSummary,
  SpiceLevel,
  TraceEvent,
  UserProfile,
} from '@/api/types'

import type { AgentStatus, TraceEvent } from '@/api/types'

export interface TraceStep extends TraceEvent {
  name: string
  state: AgentStatus
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  text: string
}
