import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import SessionsView from '@/views/SessionsView.vue'
import { makeSessionSummary } from './fixtures'

const { listSessions } = vi.hoisted(() => ({ listSessions: vi.fn() }))

vi.mock('@/api/client', () => ({
  api: { listSessions },
  ApiClientError: class ApiClientError extends Error {
    status = 0
  },
}))

async function mountSessions() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/sessions', component: SessionsView },
      { path: '/sessions/:id', component: SessionsView },
    ],
  })
  await router.push('/sessions')
  await router.isReady()

  const wrapper = mount(SessionsView, {
    global: { plugins: [createPinia(), router] },
  })
  await flushPromises()
  return wrapper
}

describe('SessionsView', () => {
  beforeEach(() => {
    listSessions.mockReset()
  })

  it('renders real session summaries from the API', async () => {
    listSessions.mockResolvedValue({
      items: [
        makeSessionSummary(),
        makeSessionSummary({
          id: 'session-2',
          title: '附近四人聚餐',
          intent: 'restaurant',
          result_count: 5,
          degraded: true,
          latency_ms: 1420,
        }),
      ],
      page: 1,
      page_size: 20,
      total: 2,
      has_next: false,
    })

    const wrapper = await mountSessions()

    expect(listSessions).toHaveBeenCalledWith({ page: 1, page_size: 20, intent: undefined })
    expect(wrapper.findAll('.session-card')).toHaveLength(2)
    expect(wrapper.text()).toContain('附近四人聚餐')
    expect(wrapper.text()).toContain('5 条结果')
    expect(wrapper.text()).toContain('降级')
    expect(wrapper.text()).toContain('1.4 s')
  })

  it('reloads with the intent filter selected by the user', async () => {
    listSessions.mockResolvedValueOnce({
      items: [makeSessionSummary()],
      page: 1,
      page_size: 20,
      total: 1,
      has_next: false,
    })
    listSessions.mockResolvedValueOnce({
      items: [makeSessionSummary()],
      page: 1,
      page_size: 20,
      total: 1,
      has_next: false,
    })

    const wrapper = await mountSessions()
    const recipeTab = wrapper.findAll('.tab').find((tab) => tab.text() === '食谱')
    expect(recipeTab).toBeDefined()
    await recipeTab!.trigger('click')
    await flushPromises()

    expect(listSessions).toHaveBeenLastCalledWith({
      page: 1,
      page_size: 20,
      intent: 'recipe',
    })
  })

  it('shows an empty state when the user has no sessions', async () => {
    listSessions.mockResolvedValue({
      items: [],
      page: 1,
      page_size: 20,
      total: 0,
      has_next: false,
    })

    const wrapper = await mountSessions()

    expect(wrapper.find('[data-test="sessions-empty"]').exists()).toBe(true)
    expect(wrapper.text()).toContain('还没有历史会话')
  })
})
