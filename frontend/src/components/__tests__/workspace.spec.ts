import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import WorkspaceView from '@/views/WorkspaceView.vue'

describe('WorkspaceView', () => {
  it('renders the intro with three quick prompts', () => {
    const wrapper = mount(WorkspaceView, {
      global: { plugins: [createPinia()] },
    })

    expect(wrapper.text()).toContain('先说一句你现在的想法')
    expect(wrapper.findAll('.quick-card')).toHaveLength(3)
    expect(wrapper.find('.empty-state').exists()).toBe(true)
  })
})
