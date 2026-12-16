<script setup lang="ts">
import { reactive } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores'
const auth = useAuthStore(), router = useRouter(), f = reactive({ name: '', email: '', password: '', confirm: '' })
const submit = () => auth.register({ name: f.name, email: f.email, password: f.password }).then(() => router.push('/verify-email')).catch(() => {})
</script>
<template><q-form @submit="submit" class="space-y-3"><h1 class="text-xl font-bold">Create your account</h1>
  <q-input v-model="f.name" label="Full name" filled :rules="[v => !!v || 'Name is required']" />
  <q-input v-model="f.email" type="email" label="Email" filled :rules="[v => /^\S+@\S+\.\S+$/.test(v) || 'Enter a valid email address']" />
  <q-input v-model="f.password" type="password" label="Password" filled :rules="[v => v.length >= 8 || 'Use at least 8 characters']" />
  <q-input v-model="f.confirm" type="password" label="Confirm password" filled :rules="[v => v === f.password || 'Passwords do not match']" />
  <div v-if="auth.error" class="text-red-300 text-sm" role="alert">{{ auth.error }}</div>
  <q-btn type="submit" label="Create account" :loading="auth.loading" class="ll-grad text-white w-full" no-caps />
  <router-link to="/login" class="text-sm">Already registered? Log in</router-link></q-form></template>
