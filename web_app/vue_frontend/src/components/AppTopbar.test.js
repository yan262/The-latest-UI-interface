// @vitest-environment happy-dom

import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import AppTopbar from './AppTopbar.vue'

function mountTopbar(props = {}) {
  return mount(AppTopbar, {
    props: {
      collapsed: false,
      isDark: false,
      modelOnline: false,
      pageTitle: 'AI 智能筛查',
      profile: { displayName: 'Screening Doctor' },
      role: 'doctor',
      ...props
    },
    global: {
      plugins: [ElementPlus]
    }
  })
}

describe('AppTopbar', () => {
  it('renders a descriptive model status pill when the inference service is offline', () => {
    const wrapper = mountTopbar({ modelOnline: false })

    const status = wrapper.find('.model-status-pill')
    expect(status.exists()).toBe(true)
    expect(status.text()).toContain('后端未启动')
    expect(status.attributes('aria-label')).toBe('推理模型状态：后端未启动')
  })

  it('renders checkpoint and device details when model metadata is available', () => {
    const wrapper = mountTopbar({
      modelOnline: true,
      modelHealth: {
        checkpoint_name: 'best_model_20260707_142105.pth',
        inference_device: 'cuda:0'
      }
    })

    expect(wrapper.find('.model-status-pill').text()).toContain('CUDA')
    expect(wrapper.text()).toContain('best_model_20260707_142105.pth')
  })
})
