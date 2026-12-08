import type { Intent, Recipe, Restaurant, SessionSummary } from '@/types'

export const recipes: Recipe[] = [
  {
    id: 'recipe-1',
    type: 'recipe',
    title: '少油麻婆豆腐',
    cover: {
      tone: 'chili',
      mark: '麻',
      kicker: '川味 · 少油版',
      chips: ['嫩豆腐', '鸡胸肉末', '豆瓣酱'],
    },
    meta: ['30 分钟', '2 人份', '微辣'],
    tags: ['低脂', '高蛋白', '川菜'],
    score: 0.92,
    reason: '符合你偏好的川味，用鸡胸肉末和少油做法替代传统肉末，花生过敏原已在候选阶段过滤。',
    evidence: '依据：口味画像 + 营养规则 + 食谱库',
    ingredients: '嫩豆腐、鸡胸肉末、豆瓣酱、花椒、蒜末',
    steps: '豆腐焯水，鸡胸肉末炒香，加入豆瓣酱与少量水，放豆腐小火焖 5 分钟，最后撒花椒粉。',
  },
  {
    id: 'recipe-2',
    type: 'recipe',
    title: '番茄菌菇豆腐煲',
    cover: {
      tone: 'sage',
      mark: '鲜',
      kicker: '清淡 · 一锅出',
      chips: ['番茄', '白玉菇', '嫩豆腐'],
    },
    meta: ['25 分钟', '2 人份', '清淡'],
    tags: ['低脂', '高纤维', '家常菜'],
    score: 0.87,
    reason: '清淡但不寡淡，番茄提供酸味，菌菇增加口感；烹饪时间比你的上限少 5 分钟。',
    evidence: '依据：时间约束 + 低脂目标 + 用户收藏相似菜品',
    ingredients: '番茄、嫩豆腐、白玉菇、鸡蛋、葱花',
    steps: '番茄炒出汁，加入菌菇和热水，放豆腐煮 8 分钟，淋蛋液，撒葱花即可。',
  },
]

export const restaurants: Restaurant[] = [
  {
    id: 'rest-1',
    type: 'restaurant',
    title: '巷里川小馆',
    image: 'https://images.unsplash.com/photo-1552566626-52f8b828add9?auto=format&fit=crop&w=900&q=80',
    meta: ['营业中', '¥76/人', '1.2 km', '★ 4.7'],
    tags: ['川菜', '四人桌', '微辣可调'],
    score: 0.9,
    reason: '距你 1.2 km，人均 76 元接近预算；有四人桌，口味可调微辣，适合本次聚餐。',
    evidence: '依据：高德 POI + 预算 + 距离衰减 + 场景匹配',
    address: '滨江区星光大道 128 号 2 层',
    hours: '11:00-14:00，17:00-22:00',
    x: 38,
    y: 45,
    route: {
      walk: '步行 12 分钟 · 1.1 km',
      drive: '驾车 6 分钟 · 1.8 km',
      transit: '公交 18 分钟 · 2.3 km',
    },
  },
  {
    id: 'rest-2',
    type: 'restaurant',
    title: '江南小灶',
    image: 'https://images.unsplash.com/photo-1550966871-3ed3cdb5ed0c?auto=format&fit=crop&w=900&q=80',
    meta: ['营业中', '¥88/人', '1.8 km', '★ 4.5'],
    tags: ['家常菜', '包间', '不辣可选'],
    score: 0.84,
    reason: '人均略高于预算，但有包间和四人桌，适合聚餐；距离仍在 3 km 范围内。',
    evidence: '依据：人数 + 包间标签 + 预算柔性匹配',
    address: '滨江区江南大道 66 号',
    hours: '10:30-21:30',
    x: 63,
    y: 34,
    route: {
      walk: '步行 22 分钟 · 1.9 km',
      drive: '驾车 7 分钟 · 2.1 km',
      transit: '公交 16 分钟 · 2.8 km',
    },
  },
  {
    id: 'rest-3',
    type: 'restaurant',
    title: '榕下食集',
    image: 'https://images.unsplash.com/photo-1424847651672-bf20a4b0982b?auto=format&fit=crop&w=900&q=80',
    meta: ['营业中', '¥72/人', '2.4 km', '★ 4.6'],
    tags: ['融合菜', '四人桌', '环境安静'],
    score: 0.81,
    reason: '预算匹配度高，环境相对安静；距离稍远，因此排序略低于前两家。',
    evidence: '依据：预算 + 环境标签 + 距离衰减',
    address: '滨江区江晖路 199 号',
    hours: '11:00-22:00',
    x: 71,
    y: 63,
    route: {
      walk: '步行 28 分钟 · 2.3 km',
      drive: '驾车 8 分钟 · 2.9 km',
      transit: '公交 21 分钟 · 3.1 km',
    },
  },
]

export const quickPrompts = [
  {
    query: '今晚想在家做个 30 分钟以内的低脂川菜，两个人吃',
    title: '30 分钟低脂川菜',
    sub: '在家做 · 2 人份',
    icon: '#i-clock',
  },
  {
    query: '附近人均 80 左右，适合四个人聚餐，不要太辣',
    title: '附近四人聚餐',
    sub: '人均 ¥80 · 微辣',
    icon: '#i-pin',
  },
  {
    query: '今晚要么在家做，要么附近吃，帮我决定',
    title: '帮我做决定',
    sub: '食谱 + 餐馆双场景',
    icon: '#i-sparkles',
  },
]

export const mockSessions: SessionSummary[] = [
  {
    id: 's-2049',
    time: '今天 18:42',
    title: '低脂川菜，两个人吃',
    query: '今晚想在家做个 30 分钟以内的低脂川菜，两个人吃',
    intent: 'recipe',
    resultCount: 2,
    degraded: false,
  },
  {
    id: 's-2048',
    time: '昨天 19:10',
    title: '四人聚餐，附近不要太辣',
    query: '附近人均 80 左右，适合四个人聚餐，不要太辣',
    intent: 'restaurant',
    resultCount: 3,
    degraded: true,
  },
  {
    id: 's-2047',
    time: '12 月 6 日 20:05',
    title: '在家做还是出去吃',
    query: '今晚要么在家做，要么附近吃，帮我决定',
    intent: 'both',
    resultCount: 5,
    degraded: false,
  },
]

/** 原型阶段的规则判断，后端接入后改用 SSE 的 intent 事件。 */
export function detectIntent(query: string): Intent {
  const wantsRecipe = /在家|做饭|食谱|菜谱|下厨|低脂川菜/.test(query)
  const wantsRestaurant = /附近|出去吃|餐馆|聚餐|探店|人均|外面|餐厅/.test(query)
  if (/帮我决定|要么/.test(query) || (wantsRecipe && wantsRestaurant)) return 'both'
  if (wantsRestaurant) return 'restaurant'
  return 'recipe'
}

export function buildTrace(intent: Intent) {
  const steps = [
    {
      name: 'Supervisor',
      detail: intent === 'both' ? '拆成食谱与餐馆两条分支' : '确定单场景执行计划',
      state: 'pending' as const,
    },
    { name: '意图路由', detail: `${intent} · 置信度 0.91`, state: 'pending' as const },
    { name: '用户画像', detail: '微辣 · 人均 ¥80 · 2 人', state: 'pending' as const },
    { name: '健康约束', detail: '花生过敏硬过滤', state: 'pending' as const },
    { name: '位置感知', detail: '星光大道 · 3 km', state: 'pending' as const },
  ]
  if (intent !== 'restaurant') {
    steps.push({ name: '食谱 RAG', detail: '召回 12 条 → 保留 2 条', state: 'pending' })
  }
  if (intent !== 'recipe') {
    steps.push({ name: '餐馆 POI', detail: '缓存命中 3 家', state: 'pending' })
    steps.push({ name: '内容聚合', detail: '补充探店标题与链接', state: 'pending' })
  }
  steps.push({ name: '个性化排序', detail: 'MMR 多样性重排', state: 'pending' })
  steps.push({ name: '推荐解释', detail: '生成理由与证据', state: 'pending' })
  return steps
}

export const assistantSummary: Record<Intent, string> = {
  recipe: '我先按时间、低脂目标和过敏原过滤了食谱，保留了 2 道适合两个人吃的菜。',
  restaurant: '我按预算、距离和营业状态筛了附近餐馆，保留了 3 家适合聚餐的选择。',
  both: '我用双场景各挑了一组：2 道在家做的食谱，3 家附近的餐馆。你可以直接比较两种选择。',
}

export const intentLabel: Record<Intent, string> = {
  recipe: '食谱',
  restaurant: '餐馆',
  both: '双场景',
}
