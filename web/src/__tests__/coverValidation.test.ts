import { describe, expect, it } from 'vitest'
import {
  COVER_MAX_SIDE,
  COVER_MIN_SIDE,
  validateCoverDimensions,
} from '../utils/coverValidation'

describe('validateCoverDimensions', () => {
  it('accepts the minimum and maximum iTunes cover sizes', () => {
    expect(validateCoverDimensions(COVER_MIN_SIDE, COVER_MIN_SIDE)).toEqual({ ok: true })
    expect(validateCoverDimensions(COVER_MAX_SIDE, COVER_MAX_SIDE)).toEqual({ ok: true })
    expect(validateCoverDimensions(2000, 2000).ok).toBe(true)
  })

  it('rejects a 1000x1000 cover as out of range', () => {
    const result = validateCoverDimensions(1000, 1000)
    expect(result.ok).toBe(false)
    expect(result.code).toBe('out_of_range')
    expect(result.message).toContain('1400')
  })

  it('rejects a non-square cover', () => {
    const result = validateCoverDimensions(1600, 1200)
    expect(result.ok).toBe(false)
    expect(result.code).toBe('not_square')
    expect(result.message).toContain('正方形')
  })

  it('rejects covers above 3000 pixels', () => {
    const result = validateCoverDimensions(3001, 3001)
    expect(result.ok).toBe(false)
    expect(result.code).toBe('out_of_range')
  })

  it('rejects unreadable dimensions', () => {
    expect(validateCoverDimensions(0, 0).ok).toBe(false)
    expect(validateCoverDimensions(Number.NaN, 1400).ok).toBe(false)
  })
})
