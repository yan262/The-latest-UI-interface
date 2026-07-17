import { describe, expect, it } from 'vitest'
import { filterSafeHistoryImages, isSafeHistoryImageSource } from './media'

describe('history image media safety', () => {
  it('accepts only JPEG and PNG base64 data image sources', () => {
    expect(isSafeHistoryImageSource('data:image/jpeg;base64,/9j/4AAQ')).toBe(true)
    expect(isSafeHistoryImageSource('DATA:IMAGE/PNG;BASE64,iVBORw0KGgo=')).toBe(true)
  })

  it.each([
    'javascript:alert(1)',
    'https://example.test/image.png',
    'http://example.test/image.jpg',
    'data:image/svg+xml;base64,PHN2Zz48L3N2Zz4=',
    'data:text/html;base64,PHNjcmlwdD4=',
    'data:image/png;base64,not-valid***',
    'data:image/jpeg;base64,YQ=',
    'data:image/png;base64,'
  ])('rejects unsafe or malformed source %s', (source) => {
    expect(isSafeHistoryImageSource(source)).toBe(false)
  })

  it('filters unsafe history thumbnails while preserving safe order', () => {
    const safeJpeg = 'data:image/jpeg;base64,/9j/4AAQ'
    const safePng = 'data:image/png;base64,iVBORw0KGgo='

    expect(filterSafeHistoryImages([
      safeJpeg,
      'javascript:alert(1)',
      safePng,
      'data:image/svg+xml;base64,PHN2Zz48L3N2Zz4='
    ])).toEqual([safeJpeg, safePng])
    expect(filterSafeHistoryImages(null)).toEqual([])
  })
})
