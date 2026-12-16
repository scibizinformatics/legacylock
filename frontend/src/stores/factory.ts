import { defineStore } from 'pinia'
import { ref } from 'vue'
export function defineListStore<T extends { id: string }>(id: string, api: { list: () => Promise<T[]>; create?: (x: Partial<T>) => Promise<T>; update?: (id: string, x: Partial<T>) => Promise<T>; remove?: (id: string) => Promise<unknown> }) {
  return defineStore(id, () => {
    const items = ref<T[]>([]), loading = ref(false), error = ref<string | null>(null)
    async function guard<R>(fn: () => Promise<R>) { loading.value = true; error.value = null; try { return await fn() } catch (e: any) { error.value = e.message; throw e } finally { loading.value = false } }
    const fetch = () => guard(async () => { items.value = await api.list() })
    const add = (x: Partial<T>) => guard(async () => { items.value.push(await api.create!(x)) })
    const edit = (id: string, x: Partial<T>) => guard(async () => { const u = await api.update!(id, x); items.value = items.value.map((i) => (i.id === id ? u : i)) })
    const remove = (id: string) => guard(async () => { await api.remove!(id); items.value = items.value.filter((i) => i.id !== id) })
    return { items, loading, error, fetch, add, edit, remove }
  })
}
