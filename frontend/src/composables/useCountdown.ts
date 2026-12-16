import { ref, computed, onMounted, onUnmounted, type Ref } from 'vue'
export function remaining(deadline: Date | null, now = Date.now()) {
  const ms = deadline ? Math.max(0, deadline.getTime() - now) : 0
  return { days: Math.floor(ms / 864e5), hours: Math.floor(ms / 36e5) % 24, minutes: Math.floor(ms / 6e4) % 60, seconds: Math.floor(ms / 1e3) % 60, expired: !!deadline && ms === 0 }
}
export function useCountdown(deadline: Ref<Date | null>) {
  const now = ref(Date.now()); let t: number
  onMounted(() => { t = window.setInterval(() => (now.value = Date.now()), 1000) })
  onUnmounted(() => clearInterval(t))
  return computed(() => remaining(deadline.value, now.value))
}
