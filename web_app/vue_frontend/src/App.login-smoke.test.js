// @vitest-environment happy-dom

import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import ElementPlus from 'element-plus'
import App from './App.vue'

vi.mock('axios', () => ({
  default: {
    get: vi.fn().mockResolvedValue({ data: { status: 'ok' } })
  }
}))

function controlAnimationFrames() {
  const callbacks = []
  vi.spyOn(window, 'requestAnimationFrame').mockImplementation((callback) => {
    callbacks.push(callback)
    return callbacks.length
  })
  return {
    flush() {
      callbacks.shift()?.(performance.now())
    }
  }
}

describe('App login smoke', () => {
  it('renders the authenticated shell after doctor login', async () => {
    localStorage.clear()
    const frames = controlAnimationFrames()
    const wrapper = mount(App, {
      attachTo: document.body,
      global: { plugins: [ElementPlus] }
    })

    await wrapper.find('input[autocomplete="current-password"]').setValue('123456')
    await wrapper.find('.captcha-row input').setValue(wrapper.find('.captcha-box').text())
    await wrapper.findAll('input[type="checkbox"]')[0].setValue(true)
    wrapper.find('.login-button').element.click()
    await flushPromises()
    frames.flush()
    await flushPromises()
    await nextTick()

    expect(wrapper.text()).toContain('医护工作台')
  })
})
