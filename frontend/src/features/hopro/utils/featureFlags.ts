import type { ApiConfig } from '@/api/useConfig'

/**
 * Evaluates whether HopRo meeting recording controls should be enabled.
 *
 * Precedence:
 * - If `config` is not yet loaded (`undefined`), fail closed (`false`) so disabled
 *   controls never flash enabled.
 * - If either `config.hopro?.recording_enabled` or `config.recording?.is_enabled`
 *   is explicitly `false`, return `false` (never overridden by a truthy fallback).
 * - Otherwise return `true` when explicitly enabled (`true`) on either flag.
 */
export function isHoproRecordingEnabled(
  config: Pick<ApiConfig, 'recording' | 'hopro'> | undefined
): boolean {
  if (!config) return false
  if (config.hopro?.recording_enabled === false) return false
  if (config.recording?.is_enabled === false) return false
  if (config.hopro?.recording_enabled === true) return true
  if (config.recording?.is_enabled === true) return true
  return false
}

/**
 * Evaluates whether HopRo AI assistant features (e.g. Ask AI) are enabled.
 *
 * Precedence:
 * - If `config` is not yet loaded (`undefined`), fail closed (`false`).
 * - If `config.hopro?.ai_enabled` is explicitly `false`, return `false`.
 * - If `config.hopro?.ai_enabled` is explicitly `true`, return `true`.
 * - If `config.hopro?.ai_enabled` is absent (`undefined`), preserve compatibility
 *   with the current FastAPI backend that has not yet added the `hopro` config block.
 */
export function isHoproAiEnabled(
  config: Pick<ApiConfig, 'hopro'> | undefined
): boolean {
  if (!config) return false
  if (config.hopro?.ai_enabled === false) return false
  if (config.hopro?.ai_enabled === true) return true
  return true
}
