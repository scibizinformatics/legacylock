<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()

// Works whether VITE_API_URL is "http://host:8000" or "http://host:8000/api/v1"
const raw = (import.meta.env.VITE_API_URL ?? 'http://localhost:8000').replace(/\/$/, '')
const API = raw.endsWith('/api/v1') ? raw : `${raw}/api/v1`

type State = 'loading' | 'success' | 'error'
const state = ref<State>('loading')
const message = ref('')

onMounted(async () => {
  const id = String(route.query.id ?? '')
  const token = String(route.query.token ?? '')

  if (!id || !token) {
    state.value = 'error'
    message.value = 'This invitation link is incomplete. Please open the link from your email again.'
    return
  }

  try {
    const res = await fetch(`${API}/beneficiaries/accept`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id, token })
    })
    const body = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(body.message ?? 'Could not accept the invitation.')
    state.value = 'success'
    message.value = 'You accepted the invitation. The person who invited you has been notified.'
  } catch (e) {
    state.value = 'error'
    message.value = e instanceof Error ? e.message : 'Something went wrong. Please try again.'
  }
})
</script>

<template>
  <div class="page">
    <div class="card">
      <h1 class="brand">LegacyLock</h1>

      <template v-if="state === 'loading'">
        <div class="spinner" aria-hidden="true"></div>
        <p>Confirming your invitation…</p>
      </template>

      <template v-else-if="state === 'success'">
        <div class="icon ok">✓</div>
        <h2>Invitation accepted</h2>
        <p>{{ message }}</p>
      </template>

      <template v-else>
        <div class="icon err">!</div>
        <h2>Couldn't accept the invitation</h2>
        <p>{{ message }}</p>
        <p class="hint">Ask the sender to send you a new invitation.</p>
      </template>
    </div>
  </div>
</template>

<style scoped>
.page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: #05070f;
  color: #e5e7eb;
  font-family: system-ui, sans-serif;
}
.card {
  width: 100%;
  max-width: 420px;
  text-align: center;
  padding: 32px 24px;
  border-radius: 16px;
  background: #0f1630;
  border: 1px solid #1e2a4f;
}
.brand { font-size: 22px; margin: 0 0 20px; }
h2 { margin: 12px 0 8px; font-size: 20px; }
p { margin: 8px 0; line-height: 1.5; color: #b6bdd0; }
.hint { font-size: 13px; color: #8b93ab; }
.icon {
  width: 56px; height: 56px; margin: 0 auto;
  border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-size: 28px; font-weight: 700;
}
.icon.ok { background: rgba(34, 197, 94, .15); color: #22c55e; }
.icon.err { background: rgba(239, 68, 68, .15); color: #ef4444; }
.spinner {
  width: 36px; height: 36px; margin: 0 auto 12px;
  border: 3px solid #1e2a4f; border-top-color: #3b82f6;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }
</style>