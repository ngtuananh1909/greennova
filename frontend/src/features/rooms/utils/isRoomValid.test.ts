import { describe, expect, it } from 'vitest'
import {
  extractRoomId,
  normalizeRoomId,
  parseRoomEntryInput,
} from './isRoomValid'

describe('isRoomValid & parseRoomEntryInput', () => {
  const origin = 'http://localhost:13000'

  it('normalizes 10-letter codes with or without hyphens and uppercase', () => {
    expect(normalizeRoomId('ABC-DEFG-HIJ')).toBe('abc-defg-hij')
    expect(normalizeRoomId('abcdefghij')).toBe('abc-defg-hij')
    expect(normalizeRoomId('123-4567-890')).toBe('123-4567-890')
  })

  it('extracts room IDs from direct codes, trailing-slash URLs, and /meetings/:slug links', () => {
    expect(extractRoomId('sdo-dvxi-pja', origin)).toEqual({
      roomId: 'sdo-dvxi-pja',
      suffix: '',
    })
    expect(extractRoomId('http://localhost:13000/sdo-dvxi-pja/', origin)).toEqual({
      roomId: 'sdo-dvxi-pja',
      suffix: '',
    })
    expect(
      extractRoomId('http://localhost:13000/meetings/sdo-dvxi-pja?tab=1', origin)
    ).toEqual({
      roomId: 'sdo-dvxi-pja',
      suffix: '?tab=1',
    })
  })

  it('rejects cross-origin links, empty strings, and invalid room codes with Vietnamese errors', () => {
    expect(extractRoomId('https://evil.example/sdo-dvxi-pja', origin)).toBeNull()
    expect(parseRoomEntryInput('', origin).ok).toBe(false)
    expect(parseRoomEntryInput('not-a-room', origin).ok).toBe(false)
    expect(parseRoomEntryInput('123-4567-890', origin).ok).toBe(false)
  })
})
