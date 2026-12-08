import { describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import WorkspaceView from '@/views/WorkspaceView.vue'
import { useRecommendationStore } from '@/stores/recommendation'
import { makeResult } from './fixtures'

describe('WorkspaceView', () => {
  it('renders the intro with three quick prompts', () => {
    const wrapper = mount(WorkspaceView, {
      global: { plugins: [createPinia()] },
    })

    expect(wrapper.text()).toContain('先说一句你现在的想法')
    expect(wrapper.findAll('.quick-card')).toHaveLength(3)
    expect(wrapper.find('.empty-state').exists()).toBe(true)
  })

  it('keeps real results visible and explains a degraded response', async () => {
    const pinia = createPinia()
    const store = useRecommendationStore(pinia)
    const result = makeResult({
      degraded: true,
      degraded_reasons: [
        {
          code: 'provider_timeout',
          provider: 'geo',
          message: '地图服务超时，已使用 24h 缓存。',
          cache_age_s: 86400,
        },
      ],
    })
    store.result = result
    store.recipes = result.recipes
    store.restaurants = result.restaurants
    store.mapState = result.map_state
    store.hasResults = true

    const wrapper = mount(WorkspaceView, {
      global: { plugins: [pinia] },
    })
    await flushPromises()

    expect(wrapper.findAll('.result-card')).toHaveLength(2)
    expect(wrapper.text()).toContain('低脂麻婆豆腐')
    expect(wrapper.text()).toContain('巷里川菜')
    expect(wrapper.find('.degraded-banner').exists()).toBe(true)
    expect(wrapper.find('.degraded-banner').text()).toContain('地图服务超时')
  })
})
