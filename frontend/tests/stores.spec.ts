import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { defineListStore } from '@/stores/factory'
const api = { list: vi.fn().mockResolvedValue([{ id: '1' }]), remove: vi.fn().mockResolvedValue({}) }
describe('list store', () => {
  beforeEach(() => setActivePinia(createPinia()))
  it('fetches and removes', async () => { const s = defineListStore<{ id: string }>('t', api)(); await s.fetch(); expect(s.items).toHaveLength(1); await s.remove('1'); expect(s.items).toHaveLength(0) })
  it('captures errors', async () => { api.list.mockRejectedValueOnce(new Error('boom')); const s = defineListStore<{ id: string }>('t2', api)(); await s.fetch().catch(() => {}); expect(s.error).toBe('boom') })
})
