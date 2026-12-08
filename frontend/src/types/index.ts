export type Intent = 'recipe' | 'restaurant' | 'both'

export type ResultFilter = 'all' | 'recipe' | 'restaurant'

export type TraceState = 'pending' | 'running' | 'done'

export interface RecipeCover {
  tone: 'chili' | 'sage'
  mark: string
  kicker: string
  chips: string[]
}

export interface Recipe {
  id: string
  type: 'recipe'
  title: string
  cover: RecipeCover
  meta: string[]
  tags: string[]
  score: number
  reason: string
  evidence: string
  ingredients: string
  steps: string
}

export interface RouteCopy {
  walk: string
  drive: string
  transit: string
}

export interface Restaurant {
  id: string
  type: 'restaurant'
  title: string
  image: string
  meta: string[]
  tags: string[]
  score: number
  reason: string
  evidence: string
  address: string
  hours: string
  x: number
  y: number
  route: RouteCopy
}

export type FoodItem = Recipe | Restaurant

export interface TraceStep {
  name: string
  detail: string
  state: TraceState
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  text: string
}

export type RouteMode = keyof RouteCopy

export interface SessionSummary {
  id: string
  time: string
  title: string
  query: string
  intent: Intent
  resultCount: number
  degraded: boolean
}
