import { beforeEach, describe, expect, it, vi } from 'vitest'

const { axios } = vi.hoisted(() => ({
  axios: {
    get: vi.fn(),
    post: vi.fn()
  }
}))

vi.mock('axios', () => ({ default: axios }))

import { createLocalRepository } from './localRepository'
import { inferenceService } from './inferenceService'

function createMemoryStorage() {
  const values = new Map()

  return {
    getItem(key) {
      return values.has(key) ? values.get(key) : null
    },
    setItem(key, value) {
      values.set(key, String(value))
    },
    removeItem(key) {
      values.delete(key)
    }
  }
}

describe('createLocalRepository', () => {
  let storage

  beforeEach(() => {
    storage = createMemoryStorage()
  })

  it('falls back to seed data when persisted JSON is corrupt', () => {
    storage.setItem('colposcreen:patients', '{broken')

    expect(createLocalRepository('patients', [{ id: 'seed' }], storage).list()).toEqual([{ id: 'seed' }])
  })

  it('keeps repository results detached from persistence', () => {
    const repository = createLocalRepository('patients', [{ id: 'seed', details: { name: 'Seed' } }], storage)
    const rows = repository.list()
    rows[0].details.name = 'Changed'

    expect(repository.list()[0].details.name).toBe('Seed')
  })

  it('replaces, upserts, removes, and clears rows', () => {
    const repository = createLocalRepository('records', [], storage)

    expect(repository.replace([{ id: 'one', value: 1 }])).toEqual([{ id: 'one', value: 1 }])
    expect(repository.upsert({ id: 'one', value: 2 })).toEqual({ id: 'one', value: 2 })
    expect(repository.upsert({ id: 'two', value: 3 })).toEqual({ id: 'two', value: 3 })
    expect(repository.remove('one')).toEqual({ id: 'one', value: 2 })
    expect(repository.list()).toEqual([{ id: 'two', value: 3 }])
    expect(repository.clear()).toEqual([])
    expect(repository.list()).toEqual([])
  })
})

describe('inferenceService', () => {
  beforeEach(() => {
    axios.get.mockReset()
    axios.post.mockReset()
  })

  it('gets raw model information with the required timeout', async () => {
    const payload = { status: 'ok' }
    axios.get.mockResolvedValue({ data: payload })

    await expect(inferenceService.getModelInfo()).resolves.toBe(payload)
    expect(axios.get).toHaveBeenCalledWith('/api/model_info', { timeout: 4000 })
  })

  it('posts all selected images as repeated files fields', async () => {
    const payload = { prediction: 1 }
    const first = new Blob(['first'], { type: 'image/jpeg' })
    const second = new Blob(['second'], { type: 'image/png' })
    axios.post.mockResolvedValue({ data: payload })

    await expect(inferenceService.predict([first, second])).resolves.toBe(payload)

    const [url, formData, options] = axios.post.mock.calls[0]
    expect(url).toBe('/api/predict')
    expect([...formData.entries()].map(([key]) => key)).toEqual(['files', 'files'])
    expect(options).toEqual({ timeout: 60000 })
  })
})
