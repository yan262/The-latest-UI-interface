// @vitest-environment happy-dom

import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import ScreeningPage from './ScreeningPage.vue'

function mountScreeningPage(props = {}) {
  return mount(ScreeningPage, {
    props: {
      isDark: false,
      modelInfo: null,
      patients: [],
      screeningPrefill: null,
      saveDiagnosis: vi.fn(),
      clearScreeningPrefill: vi.fn(),
      ...props
    },
    global: {
      plugins: [ElementPlus]
    }
  })
}

describe('ScreeningPage', () => {
  it('shows the screening workflow steps before diagnosis starts', () => {
    const wrapper = mountScreeningPage()

    const steps = wrapper.findAll('.process-step')
    expect(steps).toHaveLength(4)
    expect(steps.map((step) => step.text())).toEqual([
      '图像校验',
      '特征提取',
      '多图融合',
      '结果生成'
    ])
  })

  it('labels the image selector as a medical film console', () => {
    const wrapper = mountScreeningPage()

    expect(wrapper.find('.image-console').classes()).toContain('medical-film-console')
    expect(wrapper.find('.upload-console strong').text()).toBe('导入同一患者阴道镜图像')
  })
})
