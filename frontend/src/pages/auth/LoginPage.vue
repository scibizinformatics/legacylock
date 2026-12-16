<script setup lang="ts">
import { reactive } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores'
const auth = useAuthStore(), router = useRouter(), f = reactive({ email: '', password: '' })
const submit = () => auth.login(f).then(() => router.push('/app/dashboard')).catch(() => {})
</script>
<template><q-form @submit="submit" class="space-y-3"><h1 class="text-xl font-bold">Log in</h1>
  <q-input v-model="f.email" type="email" label="Email" filled :rules="[v => /^\S+@\S+\.\S+$/.test(v) || 'Enter a valid email address']" />
  <q-input v-model="f.password" type="password" label="Password" filled :rules="[v => v.length >= 8 || 'Use at least 8 characters']" />
  <div v-if="auth.error" class="text-red-300 text-sm" role="alert">{{ auth.error }}</div>
  <q-btn type="submit" label="Log in" :loading="auth.loading" class="ll-grad text-white w-full" no-caps />
  <div class="text-sm flex justify-between"><router-link to="/forgot-password">Forgot password?</router-link><router-link to="/register">Create account</router-link></div></q-form></template>
