// @vitest-environment happy-dom

import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import ElementPlus from 'element-plus'
import PatientsView from './PatientsView.vue'
import { createTableStubs } from './tableActionTestUtils'

const patients = [
  {
    id: 'patient-1',
    name: 'Lin Mei',
    age: 42,
    medicalNo: 'CS-2026-001',
    phone: '13800000001',
    followUpStatus: 'pending'
  }
]

function mountPatientsView() {
  return mount(PatientsView, {
    attachTo: document.body,
    props: {
      patients,
      records: [],
      savePatient: vi.fn(),
      deletePatient: vi.fn()
    },
    global: {
      plugins: [ElementPlus],
      stubs: createTableStubs('patients-table-rows')
    }
  })
}

describe('PatientsView', () => {
  it('keeps patient row actions grouped on one line', async () => {
    const wrapper = mountPatientsView()
    await nextTick()

    const actions = wrapper.find('.patient-row-actions')
    expect(actions.exists()).toBe(true)
    expect(actions.attributes('aria-label')).toBe('患者档案操作')
    expect(actions.findAll('button').map((button) => button.text())).toEqual(['筛查', '详情', '编辑', '删除'])
  })
})
