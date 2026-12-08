import { computed, reactive, ref } from 'vue'
import { defineStore } from 'pinia'
import type { HealthConstraint, SpiceLevel, UserProfile } from '@/api/types'
import { api, ApiClientError } from '@/api/client'

export const cuisineOptions = ['川菜', '家常菜', '粤菜', '江浙菜']

export const spiceOptions = ['不辣', '微辣', '中辣'] as const

export type SpiceLabel = (typeof spiceOptions)[number]

const spiceToApi: Record<SpiceLabel, SpiceLevel> = {
  不辣: 'none',
  微辣: 'mild',
  中辣: 'medium',
}

const apiToSpice: Record<SpiceLevel, SpiceLabel> = {
  none: '不辣',
  mild: '微辣',
  medium: '中辣',
  hot: '中辣',
}

const constraintDefinitions = [
  {
    key: 'peanut',
    code: 'peanut_allergy',
    name: '花生过敏',
    type: 'allergy',
    severity: 'hard',
  },
  {
    key: 'lowFat',
    code: 'low_fat',
    name: '低脂目标',
    type: 'goal',
    severity: 'goal',
  },
  {
    key: 'sugar',
    code: 'sugar_control',
    name: '控糖目标',
    type: 'goal',
    severity: 'goal',
  },
] as const

export const useProfileStore = defineStore('profile', () => {
  const loading = ref(false)
  const loaded = ref(false)
  const error = ref('')
  const nickname = ref('林')
  const city = ref('杭州')
  const spice = ref<SpiceLabel>('微辣')
  const cuisines = ref<string[]>(['川菜', '家常菜'])
  const budget = ref(80)
  const constraints = reactive({
    peanut: false,
    lowFat: false,
    sugar: false,
  })
  const items = ref<HealthConstraint[]>([])

  const enabledConstraints = computed(() => {
    const list: string[] = []
    if (constraints.peanut) list.push('花生过敏硬过滤')
    if (constraints.lowFat) list.push('低脂目标')
    if (constraints.sugar) list.push('控糖目标')
    return list
  })

  const summary = computed(() =>
    enabledConstraints.value.length
      ? `当前：${enabledConstraints.value.join('、')} 已参与下一轮排序`
      : '当前没有启用健康约束',
  )

  function applyProfile(profile: UserProfile) {
    nickname.value = profile.nickname || '林'
    city.value = profile.city || '杭州'
    spice.value = apiToSpice[profile.spice_level] ?? '微辣'
    cuisines.value = profile.cuisines ?? []
    budget.value = profile.budget_per_person ?? 80
  }

  function applyConstraints(next: HealthConstraint[]) {
    items.value = next
    for (const definition of constraintDefinitions) {
      constraints[definition.key] = next.some(
        (item) => item.code === definition.code && item.active,
      )
    }
  }

  async function load(force = false): Promise<void> {
    if (loaded.value && !force) return
    loading.value = true
    error.value = ''
    try {
      const [profile, constraintResult] = await Promise.all([
        api.getProfile(),
        api.getConstraints(),
      ])
      applyProfile(profile)
      applyConstraints(constraintResult.items)
      loaded.value = true
    } catch (caught) {
      error.value = caught instanceof ApiClientError ? caught.message : '画像加载失败'
      throw caught
    } finally {
      loading.value = false
    }
  }

  async function syncConstraint(
    definition: (typeof constraintDefinitions)[number],
    desired: boolean,
  ): Promise<void> {
    const existing = items.value.find((item) => item.code === definition.code)
    if (existing) {
      if (existing.active !== desired) {
        await api.updateConstraint(existing.id, { active: desired })
      }
      return
    }
    if (!desired) return
    await api.createConstraint({
      code: definition.code,
      name: definition.name,
      type: definition.type,
      severity: definition.severity,
      active: true,
      note: '',
    })
  }

  async function save(): Promise<void> {
    loading.value = true
    error.value = ''
    try {
      await api.updateProfile({
        nickname: nickname.value,
        city: city.value,
        budget_per_person: budget.value,
        spice_level: spiceToApi[spice.value],
        cuisines: cuisines.value,
        household_size: 2,
      })
      for (const definition of constraintDefinitions) {
        await syncConstraint(definition, constraints[definition.key])
      }
      await load(true)
    } catch (caught) {
      error.value = caught instanceof ApiClientError ? caught.message : '画像保存失败'
      throw caught
    } finally {
      loading.value = false
    }
  }

  function toggleCuisine(name: string) {
    cuisines.value = cuisines.value.includes(name)
      ? cuisines.value.filter((item) => item !== name)
      : [...cuisines.value, name]
  }

  return {
    loading,
    loaded,
    error,
    nickname,
    city,
    spice,
    cuisines,
    budget,
    constraints,
    items,
    enabledConstraints,
    summary,
    load,
    save,
    toggleCuisine,
  }
})
