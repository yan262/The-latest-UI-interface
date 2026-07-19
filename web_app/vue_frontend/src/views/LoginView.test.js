// @vitest-environment happy-dom

import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import ElementPlus from 'element-plus'
import LoginView from './LoginView.vue'

const demoUsers = [
  { id: 'user-doctor', username: 'doctor', role: 'doctor', enabled: true },
  { id: 'user-admin', username: 'admin', role: 'admin', enabled: true }
]

function mountLoginView() {
  return mount(LoginView, {
    attachTo: document.body,
    props: { users: demoUsers },
    global: {
      plugins: [ElementPlus]
    }
  })
}

function controlAnimationFrames() {
  const callbacks = []
  vi.spyOn(window, 'requestAnimationFrame').mockImplementation((callback) => {
    callbacks.push(callback)
    return callbacks.length
  })

  return {
    get pending() {
      return callbacks.length
    },
    flush() {
      callbacks.shift()?.(performance.now())
    }
  }
}

async function fillValidForm(wrapper, username = 'doctor') {
  await wrapper.find('input[autocomplete="username"]').setValue(username)
  await wrapper.find('input[autocomplete="current-password"]').setValue('123456')
  await wrapper.find('.captcha-row input').setValue(wrapper.find('.captcha-box').text())
  await wrapper.findAll('input[type="checkbox"]')[0].setValue(true)
}

async function clickLogin(wrapper) {
  wrapper.find('.login-button').element.click()
  await flushPromises()
  await nextTick()
}

async function submitForm(wrapper) {
  wrapper.vm.$.setupState.submitLogin()
  await flushPromises()
  await nextTick()
}

afterEach(() => {
  vi.restoreAllMocks()
  document.body.innerHTML = ''
})

describe('LoginView', () => {
  it('renders the local colposcope visual with a complete system title', () => {
    const wrapper = mountLoginView()

    const heroImage = wrapper.find('.login-hero-image')
    expect(heroImage.exists()).toBe(true)
    expect(heroImage.attributes('alt')).toBe('阴道镜筛查设备')
    expect(wrapper.find('.hero-copy h1').text()).toBe('基于阴道镜图像的宫颈癌筛查系统')
  })

  it('clears a stale role mismatch when the username is corrected', async () => {
    const frames = controlAnimationFrames()
    const wrapper = mountLoginView()
    await fillValidForm(wrapper, 'admin')
    expect(wrapper.vm.$.setupState.form).toMatchObject({
      username: 'admin',
      password: '123456',
      captcha: wrapper.find('.captcha-box').text(),
      role: 'doctor',
      agree: true
    })

    await submitForm(wrapper)

    expect(wrapper.emitted('login')).toBeUndefined()
    expect(wrapper.vm.$.setupState.validationErrors.role).toBe('选择的登录角色与账号不匹配')

    await wrapper.find('input[autocomplete="username"]').setValue('doctor')
    await submitForm(wrapper)
    expect(frames.pending).toBe(1)
    frames.flush()
    await flushPromises()

    expect(wrapper.emitted('login')).toEqual([[
      { username: 'doctor', userId: 'user-doctor', role: 'doctor', remember: false }
    ]])
  })

  it('clears a stale credential error when the username is corrected', async () => {
    const frames = controlAnimationFrames()
    const wrapper = mountLoginView()
    await fillValidForm(wrapper, 'unknown')

    await submitForm(wrapper)

    expect(wrapper.emitted('login')).toBeUndefined()
    expect(wrapper.vm.$.setupState.validationErrors.password).toBe('账号或密码错误')

    await wrapper.find('input[autocomplete="username"]').setValue('doctor')
    expect(wrapper.vm.$.setupState.validationErrors.password).toBeUndefined()
    await submitForm(wrapper)
    expect(frames.pending).toBe(1)
    frames.flush()
    await flushPromises()

    expect(wrapper.emitted('login')).toEqual([[
      { username: 'doctor', userId: 'user-doctor', role: 'doctor', remember: false }
    ]])
  })

  it('renders loading for a frame before emitting a valid login', async () => {
    const frames = controlAnimationFrames()
    const wrapper = mountLoginView()
    await fillValidForm(wrapper)

    await clickLogin(wrapper)

    expect(wrapper.find('.login-button').classes()).toContain('is-loading')
    expect(wrapper.emitted('login')).toBeUndefined()
    expect(frames.pending).toBe(1)

    frames.flush()
    await flushPromises()
    await nextTick()

    expect(wrapper.emitted('login')).toHaveLength(1)
    expect(wrapper.find('.login-button').classes()).not.toContain('is-loading')
  })
})
