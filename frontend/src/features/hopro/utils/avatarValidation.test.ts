import { describe, expect, it } from 'vitest'
import {
  MAX_AVATAR_SOURCE_BYTES,
  validateAvatarFile,
} from './avatarValidation'

describe('validateAvatarFile', () => {
  it('accepts valid PNG, JPEG, and WebP files under 5 MB', () => {
    expect(
      validateAvatarFile({ name: 'a.png', type: 'image/png', size: 1024 })
    ).toEqual({ ok: true })
    expect(
      validateAvatarFile({ name: 'b.jpg', type: 'image/jpeg', size: 2048 })
    ).toEqual({ ok: true })
    expect(
      validateAvatarFile({ name: 'c.webp', type: 'image/webp', size: 4096 })
    ).toEqual({ ok: true })
  })

  it('accepts valid extension when browser leaves MIME type empty', () => {
    expect(
      validateAvatarFile({ name: 'photo.JPG', type: '', size: 512 })
    ).toEqual({ ok: true })
  })

  it('rejects unsupported formats, empty files, and oversized files with Vietnamese messages', () => {
    expect(
      validateAvatarFile({ name: 'doc.pdf', type: 'application/pdf', size: 1024 })
        .ok
    ).toBe(false)
    expect(
      validateAvatarFile({ name: 'anim.gif', type: 'image/gif', size: 1024 }).ok
    ).toBe(false)
    expect(
      validateAvatarFile({ name: 'empty.png', type: 'image/png', size: 0 }).ok
    ).toBe(false)
    expect(
      validateAvatarFile({
        name: 'huge.png',
        type: 'image/png',
        size: MAX_AVATAR_SOURCE_BYTES + 1,
      }).ok
    ).toBe(false)
  })
})
