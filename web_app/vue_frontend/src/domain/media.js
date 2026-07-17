const SAFE_IMAGE_DATA_URL = /^data:image\/(?:jpeg|png);base64,([A-Za-z0-9+/]*={0,2})$/i
const BASE64_PAYLOAD = /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/

export function isSafeHistoryImageSource(source) {
  if (typeof source !== 'string') return false

  const match = source.match(SAFE_IMAGE_DATA_URL)
  if (!match) return false
  const payload = match[1]

  return payload.length > 0 && payload.length % 4 === 0 && BASE64_PAYLOAD.test(payload)
}

export function filterSafeHistoryImages(sources) {
  return Array.isArray(sources) ? sources.filter(isSafeHistoryImageSource) : []
}
