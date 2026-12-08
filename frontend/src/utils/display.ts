import type {
  BusinessHours,
  BusinessStatus,
  Intent,
  RecipeItem,
  RestaurantItem,
  RouteMode,
} from '@/api/types'

const modeLabels: Record<RouteMode, string> = {
  walking: '步行',
  driving: '驾车',
  transit: '公交',
}

export function formatDistance(distanceM: number): string {
  if (distanceM < 1000) return `${Math.max(0, Math.round(distanceM))} 米`
  return `${(distanceM / 1000).toFixed(1)} km`
}

export function formatMoney(value: number | null): string {
  return value === null ? '价格未知' : `¥${value.toFixed(0)}/人`
}

export function businessStatusLabel(status: BusinessStatus): string {
  if (status === 'open') return '营业中'
  if (status === 'closed') return '休息中'
  return '营业状态未知'
}

export function difficultyLabel(difficulty: string): string {
  if (difficulty === 'easy') return '简单'
  if (difficulty === 'medium') return '中等'
  if (difficulty === 'hard') return '较难'
  return difficulty
}

export function formatHours(hours: BusinessHours[]): string {
  if (!hours.length) return '营业时间未知'
  return hours.map((item) => `${item.open}-${item.close}`).join('，')
}

export function recipeMeta(item: RecipeItem): string[] {
  const meta = [`${item.cook_time_min} 分钟`, `${item.servings} 人份`]
  if (item.nutrition.kcal !== null) meta.push(`${Math.round(item.nutrition.kcal)} kcal`)
  else meta.push(difficultyLabel(item.difficulty))
  return meta
}

export function restaurantMeta(item: RestaurantItem): string[] {
  return [
    businessStatusLabel(item.business_status),
    formatMoney(item.avg_cost),
    formatDistance(item.distance_m),
    item.rating === null ? '暂无评分' : `★ ${item.rating.toFixed(1)}`,
  ]
}

export function formatDateTime(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('zh-CN', {
    month: 'numeric',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

export function intentLabel(intent: Intent): string {
  if (intent === 'recipe') return '在家做'
  if (intent === 'restaurant') return '出去吃'
  return '双场景'
}

export function formatLatency(ms: number): string {
  if (!Number.isFinite(ms) || ms <= 0) return '耗时未知'
  return ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(1)} s`
}

export function routeEstimate(
  item: RestaurantItem,
  mode: RouteMode,
): { distance_m: number; duration_s: number; text: string } {
  const saved = item.route_summary[mode]
  if (saved) {
    return {
      ...saved,
      text: `${modeLabels[mode]} ${Math.max(1, Math.round(saved.duration_s / 60))} 分钟 · ${formatDistance(saved.distance_m)}`,
    }
  }
  const factors: Record<RouteMode, [number, number]> = {
    walking: [1.12, 1.25],
    driving: [1.35, 8],
    transit: [1.5, 3.2],
  }
  const [factor, speed] = factors[mode]
  const distance = Math.max(1, Math.round(item.distance_m * factor))
  const duration = Math.max(60, Math.round(distance / speed))
  return {
    distance_m: distance,
    duration_s: duration,
    text: `${modeLabels[mode]} ${Math.max(1, Math.round(duration / 60))} 分钟 · ${formatDistance(distance)}`,
  }
}

function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value))
}

export function mapPosition(
  item: RestaurantItem,
  origin = { lat: 30.2084, lng: 120.2115 },
): { left: string; top: string } {
  const left = 50 + clamp(((item.location.lng - origin.lng) / 0.02) * 100, -40, 40)
  const top = 50 - clamp(((item.location.lat - origin.lat) / 0.02) * 100, -40, 40)
  return { left: `${left}%`, top: `${top}%` }
}

export function recipeCover(item: RecipeItem): {
  tone: 'chili' | 'sage'
  mark: string
  kicker: string
  chips: string[]
} {
  const spicy = item.tags.some((tag) => /川|辣|湘/.test(tag)) || /川|辣|湘/.test(item.cuisine)
  return {
    tone: spicy ? 'chili' : 'sage',
    mark: item.cuisine.slice(0, 1) || item.title.slice(0, 1),
    kicker: `${item.cuisine || '家常'} · ${difficultyLabel(item.difficulty)}`,
    chips: item.ingredients.slice(0, 3).map((ingredient) => ingredient.name),
  }
}

export function ingredientText(item: RecipeItem): string {
  if (!item.ingredients.length) return '暂无食材信息'
  return item.ingredients
    .map((ingredient) => {
      const amount = ingredient.amount_text || (
        ingredient.amount !== null ? `${ingredient.amount}${ingredient.unit}` : ''
      )
      return `${ingredient.name}${amount ? ` ${amount}` : ''}`
    })
    .join('、')
}

export function stepText(item: RecipeItem): string {
  return item.steps.map((step) => `${step.order}. ${step.text}`).join(' ')
}
