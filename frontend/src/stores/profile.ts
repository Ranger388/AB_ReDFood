import { computed, reactive, ref } from 'vue'
import { defineStore } from 'pinia'

export const cuisineOptions = ['川菜', '家常菜', '粤菜', '江浙菜']

export const spiceOptions = ['不辣', '微辣', '中辣'] as const

export type SpiceLevel = (typeof spiceOptions)[number]

export const useProfileStore = defineStore('profile', () => {
  const spice = ref<SpiceLevel>('微辣')
  const cuisines = ref<string[]>(['川菜', '家常菜'])
  const budget = ref(80)
  const constraints = reactive({
    peanut: true,
    lowFat: true,
    sugar: false,
  })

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

  function toggleCuisine(name: string) {
    cuisines.value = cuisines.value.includes(name)
      ? cuisines.value.filter((item) => item !== name)
      : [...cuisines.value, name]
  }

  return { spice, cuisines, budget, constraints, enabledConstraints, summary, toggleCuisine }
})
