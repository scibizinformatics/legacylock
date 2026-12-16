<script setup lang="ts">
import { computed } from 'vue'
import { useAuthStore } from '@/stores'
const auth = useAuthStore()
const features = [
  ['inventory_2', 'Digital vault', 'Store the assets and instructions you want passed on, in one protected place.'],
  ['group', 'Beneficiaries', 'Name who receives what, and keep that list current as life changes.'],
  ['verified', 'Check-ins', 'Confirm you are still active on a schedule you choose. Missed check-ins start the countdown.'],
  ['tune', 'Release conditions', 'Set the rules that must be met before anything is released, so nothing moves early.']
]
const steps = ['Add your assets and beneficiaries', 'Set your check-in schedule and release conditions', 'Check in as usual. If you stop, your conditions decide what happens next.']
const security = [
  ['key_off', 'No keys, no seed phrases', 'LegacyLock never asks for your recovery phrase or private keys. Your wallet signs every transaction itself.'],
  ['enhanced_encryption', 'Encrypted in your browser', 'Documents are encrypted with AES-256-GCM before upload, and the key is not kept on our servers.'],
  ['fact_check', 'Verified on the blockchain', 'We confirm funding and releases against Bitcoin Cash data instead of trusting the app screen.']
]
const contractSteps = [
  ['Fund', 'You lock BCH in a contract address made for your vault.'],
  ['Check in', 'While you check in, the contract blocks any claim.'],
  ['Claim', 'Once your condition is met, beneficiaries claim their set shares.'],
  ['Refund', 'Before release, only you can take the funds back.']
]
const faqs = [
  ['Which blockchain and wallet does LegacyLock use?', 'Bitcoin Cash (BCH), with the Paytaca wallet connected through the WizardConnect protocol.'],
  ['Can LegacyLock move my funds?', 'No. Funds sit in a smart contract, and only the rules written into it can release them.'],
  ['What release conditions are available?', 'A fixed date, or inactivity: a set number of days without a check-in.'],
  ['What happens to my documents?', 'They are encrypted in your browser before upload. Releasing BCH and unlocking documents are separate steps.'],
  ['Can I change my mind after funding?', 'Yes. Before release, the owner can refund the contract back to their own wallet.']
]
const cta = computed(() => auth.isAuthenticated ? { to: '/app/dashboard', label: 'Go to dashboard' } : { to: '/register', label: 'Get started' })
</script>
<template>
  <div class="min-h-screen" style="background:radial-gradient(ellipse at top,#18264f,#05070f 65%)">
    <header class="max-w-5xl mx-auto px-4 py-5 flex items-center justify-between">
      <router-link to="/" class="text-xl font-extrabold flex items-center gap-2 text-white no-underline"><q-icon name="lock" class="text-accent-violet" /> LegacyLock</router-link>
      <nav class="flex items-center gap-2">
        <a href="#how" class="hidden md:inline px-3 text-sm opacity-80 hover:opacity-100">How it works</a>
        <a href="#security" class="hidden md:inline px-3 text-sm opacity-80 hover:opacity-100">Security</a>
        <a href="#faq" class="hidden md:inline px-3 text-sm opacity-80 hover:opacity-100">FAQ</a>
        <q-btn v-if="!auth.isAuthenticated" flat no-caps label="Log in" to="/login" />
        <q-btn no-caps :label="cta.label" :to="cta.to" class="ll-grad text-white" />
      </nav>
    </header>

    <main>
      <section class="max-w-3xl mx-auto px-4 pt-16 pb-14 text-center">
        <h1 class="text-4xl md:text-5xl font-extrabold leading-tight">Your digital legacy, released only when your conditions are met.</h1>
        <p class="mt-5 text-lg opacity-75">LegacyLock lets you set aside digital assets for the people you choose, and decide exactly when and how they get access.</p>
        <div class="mt-8 flex flex-wrap gap-3 justify-center">
          <q-btn no-caps size="lg" :label="cta.label" :to="cta.to" class="ll-grad text-white" />
          <q-btn v-if="!auth.isAuthenticated" no-caps size="lg" outline label="Log in" to="/login" />
        </div>
      </section>

      <section class="max-w-5xl mx-auto px-4 pb-14" aria-labelledby="features-h">
        <h2 id="features-h" class="text-2xl font-bold text-center mb-8">What you can do</h2>
        <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div v-for="[icon, title, text] in features" :key="title" class="ll-card p-5">
            <q-icon :name="icon" size="28px" class="text-accent-blue" />
            <h3 class="text-lg font-bold leading-snug mt-3 mb-1 break-words">{{ title }}</h3>
            <p class="text-sm opacity-70">{{ text }}</p>
          </div>
        </div>
      </section>

      <section id="how" class="max-w-3xl mx-auto px-4 pb-16" aria-labelledby="how-h">
        <h2 id="how-h" class="text-2xl font-bold text-center mb-8">How it works</h2>
        <ol class="space-y-3">
          <li v-for="(s, i) in steps" :key="s" class="ll-card p-4 flex items-center gap-4">
            <span class="ll-grad text-white font-bold rounded-full w-8 h-8 grid place-items-center shrink-0">{{ i + 1 }}</span>
            <span>{{ s }}</span>
          </li>
        </ol>
      </section>

      <section id="security" class="max-w-5xl mx-auto px-4 pb-16" aria-labelledby="sec-h">
        <h2 id="sec-h" class="text-2xl font-bold text-center mb-8">Built on blockchain security</h2>
        <div class="grid gap-4 md:grid-cols-3">
          <div v-for="[icon, title, text] in security" :key="title" class="ll-card p-5">
            <q-icon :name="icon" size="28px" class="text-accent-violet" />
            <h3 class="text-lg font-bold leading-snug mt-3 mb-1">{{ title }}</h3>
            <p class="text-sm opacity-70">{{ text }}</p>
          </div>
        </div>
      </section>

      <section class="max-w-5xl mx-auto px-4 pb-16" aria-labelledby="sc-h">
        <h2 id="sc-h" class="text-2xl font-bold text-center mb-2">The smart contract, in plain words</h2>
        <p class="text-center opacity-70 mb-8 max-w-2xl mx-auto">Your rules are written into a Bitcoin Cash contract. The network enforces them, not a company or a database.</p>
        <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div v-for="([t, d], i) in contractSteps" :key="t" class="ll-card p-5">
            <div class="text-sm opacity-60">Step {{ i + 1 }}</div>
            <h3 class="text-lg font-bold leading-snug mt-1 mb-1">{{ t }}</h3>
            <p class="text-sm opacity-70">{{ d }}</p>
          </div>
        </div>
      </section>

      <section id="faq" class="max-w-3xl mx-auto px-4 pb-16" aria-labelledby="faq-h">
        <h2 id="faq-h" class="text-2xl font-bold text-center mb-8">Frequently asked questions</h2>
        <div class="space-y-3">
          <q-expansion-item v-for="[q, a] in faqs" :key="q" :label="q" class="ll-card" header-class="font-semibold" expand-separator>
            <div class="px-4 pb-4 text-sm opacity-80">{{ a }}</div>
          </q-expansion-item>
        </div>
      </section>
    </main>

    <footer class="border-t border-white/10 py-8 text-sm">
      <div class="max-w-5xl mx-auto px-4 flex flex-wrap items-center justify-between gap-3">
        <span class="font-bold flex items-center gap-2"><q-icon name="lock" class="text-accent-violet" /> LegacyLock</span>
        <nav class="flex gap-4 opacity-70"><a href="#how">How it works</a><a href="#security">Security</a><a href="#faq">FAQ</a><router-link to="/login">Log in</router-link></nav>
        <span class="opacity-50">&copy; {{ new Date().getFullYear() }} LegacyLock</span>
      </div>
    </footer>
  </div>
</template>
