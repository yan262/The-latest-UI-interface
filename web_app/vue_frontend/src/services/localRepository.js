const PREFIX = 'colposcreen:'
const fallbackValues = new Map()

function clone(value) {
  return JSON.parse(JSON.stringify(value))
}

function defaultStorage() {
  if (typeof localStorage !== 'undefined') return localStorage

  return {
    getItem(key) {
      return fallbackValues.has(key) ? fallbackValues.get(key) : null
    },
    setItem(key, value) {
      fallbackValues.set(key, String(value))
    },
    removeItem(key) {
      fallbackValues.delete(key)
    }
  }
}

export function createLocalRepository(key, seed = [], storage = defaultStorage()) {
  const storageKey = `${PREFIX}${key}`

  function write(rows) {
    const nextRows = clone(rows)
    storage.setItem(storageKey, JSON.stringify(nextRows))
    return nextRows
  }

  function load() {
    const persisted = storage.getItem(storageKey)
    if (persisted === null) return write(seed)

    try {
      const rows = JSON.parse(persisted)
      if (!Array.isArray(rows)) throw new Error('Persisted repository data must be an array')
      return rows
    } catch {
      return write(seed)
    }
  }

  function list() {
    return clone(load())
  }

  function replace(rows) {
    if (!Array.isArray(rows)) throw new TypeError('Repository rows must be an array')
    return clone(write(rows))
  }

  function upsert(row) {
    if (!row?.id) throw new Error('Repository row id is required')

    const rows = load()
    const nextRow = clone(row)
    const index = rows.findIndex((item) => item.id === nextRow.id)
    if (index === -1) rows.push(nextRow)
    else rows[index] = nextRow
    write(rows)
    return clone(nextRow)
  }

  function remove(id) {
    const rows = load()
    const index = rows.findIndex((item) => item.id === id)
    if (index === -1) return null

    const [removed] = rows.splice(index, 1)
    write(rows)
    return clone(removed)
  }

  function clear() {
    return replace([])
  }

  return { list, replace, upsert, remove, clear }
}
