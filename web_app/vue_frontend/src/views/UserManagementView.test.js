// @vitest-environment happy-dom

import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import ElementPlus, { ElMessageBox } from 'element-plus'
import UserManagementView from './UserManagementView.vue'
import { createTableStubs } from './tableActionTestUtils'

const users = [
  {
    id: 'user-admin',
    username: 'admin',
    displayName: 'System Admin',
    role: 'admin',
    department: 'Administration',
    enabled: true
  }
]

function mountUserManagementView(propOverrides = {}) {
  const saveUser = vi.fn((user) => user)
  const addLog = vi.fn()
  return mount(UserManagementView, {
    attachTo: document.body,
    props: {
      users,
      session: { userId: 'other-admin', username: 'other', role: 'admin' },
      saveUser,
      toggleUser: vi.fn(),
      addLog,
      ...propOverrides
    },
    global: {
      plugins: [ElementPlus],
      stubs: createTableStubs('users-table-rows')
    }
  })
}

describe('UserManagementView', () => {
  it('keeps user row actions grouped on one line', async () => {
    const wrapper = mountUserManagementView()
    await nextTick()

    const actions = wrapper.find('.user-row-actions')
    expect(actions.exists()).toBe(true)
    expect(actions.attributes('aria-label')).toBe('用户管理操作')
    expect(actions.findAll('button').map((button) => button.text())).toEqual(['编辑', '重置密码', '停用'])
  })

  it('resets a user password to the default credential', async () => {
    const saveUser = vi.fn((user) => user)
    const addLog = vi.fn()
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValueOnce('confirm')
    const wrapper = mountUserManagementView({ saveUser, addLog })
    await nextTick()

    await wrapper.find('.user-row-actions').findAll('button')[1].trigger('click')
    await nextTick()

    expect(saveUser).toHaveBeenCalledWith(expect.objectContaining({
      id: 'user-admin',
      username: 'admin',
      password: '123456'
    }))
    expect(addLog).toHaveBeenCalledWith(expect.objectContaining({ module: 'users', action: 'reset-password', detail: 'admin' }))
  })
})
