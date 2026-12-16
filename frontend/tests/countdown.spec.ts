import { describe, it, expect } from 'vitest'
import { remaining } from '@/composables/useCountdown'
describe('remaining', () => {
  it('splits a deadline into units', () => { const r = remaining(new Date(2e6 + 90061000), 2e6); expect(r).toMatchObject({ days: 1, hours: 1, minutes: 1, seconds: 1, expired: false }) })
  it('clamps expired deadlines to zero', () => expect(remaining(new Date(0), 5000).expired).toBe(true))
})
