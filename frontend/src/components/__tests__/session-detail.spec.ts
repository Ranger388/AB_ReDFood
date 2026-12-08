import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import SessionDetailView from '@/views/SessionDetailView.vue'

describe('SessionDetailView', () => {
  it('renders a read-only snapshot from the session id', async () => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [{ path: '/sessions/:id', component: SessionDetailView }],
    })
    await router.push('/sessions/s-2049')
    await router.isReady()

    const wrapper = mount(SessionDetailView, {
      global: { plugins: [createPinia(), router] },
    })

    expect(wrapper.text()).toContain('当时的推荐结果快照')
    expect(wrapper.findAll('.result-card')).toHaveLength(2)
    expect(wrapper.find('.card-actions').exists()).toBe(false)
  })
})
