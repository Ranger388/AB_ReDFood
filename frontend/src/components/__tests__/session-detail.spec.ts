import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import SessionDetailView from '@/views/SessionDetailView.vue'
import { makeSessionDetail } from './fixtures'

const { getSession } = vi.hoisted(() => ({ getSession: vi.fn() }))

vi.mock('@/api/client', () => ({
  api: { getSession },
  ApiClientError: class ApiClientError extends Error {
    status = 0
    code = 'HTTP_ERROR'
  },
}))

async function mountDetail(id = 'session-1') {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/sessions/:id', component: SessionDetailView }],
  })
  await router.push(`/sessions/${id}`)
  await router.isReady()

  const wrapper = mount(SessionDetailView, {
    global: { plugins: [createPinia(), router] },
  })
  await flushPromises()
  return wrapper
}

describe('SessionDetailView', () => {
  beforeEach(() => {
    getSession.mockReset()
  })

  it('renders the read-only snapshot returned by the API', async () => {
    getSession.mockResolvedValue(makeSessionDetail())

    const wrapper = await mountDetail()

    expect(getSession).toHaveBeenCalledWith('session-1')
    expect(wrapper.text()).toContain('这是当时的推荐结果快照')
    expect(wrapper.text()).toContain('当时结论')
    expect(wrapper.findAll('.result-card')).toHaveLength(2)
    expect(wrapper.find('.card-actions').exists()).toBe(false)
  })

  it('keeps the degraded banner from the saved result', async () => {
    const detail = makeSessionDetail()
    detail.result = {
      ...detail.result,
      degraded: true,
      degraded_reasons: [
        {
          code: 'provider_timeout',
          provider: 'geo',
          message: '地图服务超时，已使用缓存。',
          cache_age_s: 3600,
        },
      ],
    }
    getSession.mockResolvedValue(detail)

    const wrapper = await mountDetail()

    expect(wrapper.find('.degraded-banner').exists()).toBe(true)
    expect(wrapper.text()).toContain('地图服务超时，已使用缓存。')
    expect(wrapper.findAll('.result-card')).toHaveLength(2)
  })

  it('shows a missing-session state when the snapshot cannot be loaded', async () => {
    getSession.mockRejectedValue(new Error('not found'))

    const wrapper = await mountDetail('missing')

    expect(wrapper.find('[data-test="snapshot-empty"]').exists()).toBe(true)
    expect(wrapper.text()).toContain('没有找到这次会话')
  })
})
