// @vitest-environment happy-dom

import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import ElementPlus from 'element-plus'
import RecordsView from './RecordsView.vue'
import { createTableStubs } from './tableActionTestUtils'

const records = [
  {
    id: 'record-1',
    patientName: 'Lin Mei',
    medicalNo: 'CS-2026-001',
    prediction: 1,
    predictionLabel: 'Abnormal',
    abnormalProb: 0.84,
    normalProb: 0.16,
    inferenceTime: 0.82,
    imageCount: 4,
    createdAt: '2026-07-16T17:30:00.000Z'
  }
]

function mountRecordsView() {
  return mount(RecordsView, {
    attachTo: document.body,
    props: {
      records,
      deleteRecord: vi.fn(),
      clearRecords: vi.fn()
    },
    global: {
      plugins: [ElementPlus],
      stubs: createTableStubs('records-table-rows')
    }
  })
}

describe('RecordsView', () => {
  it('keeps row detail and delete actions grouped on one line', async () => {
    const wrapper = mountRecordsView()
    await nextTick()

    const actions = wrapper.find('.record-row-actions')
    expect(actions.exists()).toBe(true)
    expect(actions.attributes('aria-label')).toBe('筛查记录操作')
    expect(actions.findAll('button').map((button) => button.text())).toEqual(['详情', '删除'])
  })
})
