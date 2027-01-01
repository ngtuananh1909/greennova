import { describe, expect, it } from 'vitest'
import { isHoproAiEnabled, isHoproRecordingEnabled } from './featureFlags'

describe('HopRo runtime feature flags', () => {
  describe('isHoproRecordingEnabled', () => {
    it('fails closed when config is absent', () => {
      expect(isHoproRecordingEnabled(undefined)).toBe(false)
      expect(isHoproRecordingEnabled({})).toBe(false)
    })

    it('returns false when either flag is explicitly false (no accidental fallback to true)', () => {
      expect(
        isHoproRecordingEnabled({
          recording: { is_enabled: false },
          hopro: { recording_enabled: true },
        })
      ).toBe(false)
      expect(
        isHoproRecordingEnabled({
          recording: { is_enabled: true },
          hopro: { recording_enabled: false },
        })
      ).toBe(false)
      expect(
        isHoproRecordingEnabled({
          recording: { is_enabled: false },
        })
      ).toBe(false)
      expect(
        isHoproRecordingEnabled({
          hopro: { recording_enabled: false },
        })
      ).toBe(false)
    })

    it('returns true when enabled and not disabled by the counterpart flag', () => {
      expect(
        isHoproRecordingEnabled({
          recording: { is_enabled: true },
        })
      ).toBe(true)
      expect(
        isHoproRecordingEnabled({
          hopro: { recording_enabled: true },
        })
      ).toBe(true)
      expect(
        isHoproRecordingEnabled({
          recording: { is_enabled: true },
          hopro: { recording_enabled: true },
        })
      ).toBe(true)
    })
  })

  describe('isHoproAiEnabled', () => {
    it('fails closed when config is absent', () => {
      expect(isHoproAiEnabled(undefined)).toBe(false)
    })

    it('returns false when hopro.ai_enabled is explicitly false', () => {
      expect(isHoproAiEnabled({ hopro: { ai_enabled: false } })).toBe(false)
    })

    it('returns true when hopro.ai_enabled is explicitly true', () => {
      expect(isHoproAiEnabled({ hopro: { ai_enabled: true } })).toBe(true)
    })

    it('preserves backward compatibility when hopro block is absent on current backend', () => {
      expect(isHoproAiEnabled({})).toBe(true)
      expect(isHoproAiEnabled({ hopro: {} })).toBe(true)
    })
  })
})
