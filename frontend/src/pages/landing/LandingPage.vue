<!-- src/pages/landing/LandingPage.vue -->
<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, type Directive } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores'

const auth = useAuthStore()
const router = useRouter()
const goLogin = () => router.push('/login')

const reduceMotion =
  typeof window !== 'undefined' &&
  window.matchMedia('(prefers-reduced-motion: reduce)').matches

// ---- scroll reveal: v-reveal (optional delay in ms) ----
const vReveal: Directive<HTMLElement, number | undefined> = {
  mounted(el, binding) {
    el.classList.add('reveal')
    if (binding.value) el.style.transitionDelay = `${binding.value}ms`
    if (reduceMotion || !('IntersectionObserver' in window)) {
      el.classList.add('is-visible')
      return
    }
    const io = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          el.classList.add('is-visible')
          io.disconnect()
        }
      },
      { threshold: 0.15 },
    )
    io.observe(el)
    ;(el as any)._io = io
  },
  unmounted(el) {
    ;(el as any)._io?.disconnect()
  },
}

// ---- scroll position: header blur, progress bar, parallax ----
const root = ref<HTMLElement | null>(null)
const scrolled = ref(false)
const progress = ref(0)
let raf = 0

function onScroll() {
  if (raf) return
  raf = requestAnimationFrame(() => {
    raf = 0
    const y = window.scrollY
    scrolled.value = y > 12
    const max = document.documentElement.scrollHeight - window.innerHeight
    progress.value = max > 0 ? Math.min(1, y / max) : 0
    if (!reduceMotion) root.value?.style.setProperty('--sy', String(y))
  })
}

// ---- live countdown in the demo vault card ----
const left = ref(29 * 86400 + 23 * 3600 + 41 * 60)
const pad = (n: number) => String(n).padStart(2, '0')
const dd = computed(() => pad(Math.floor(left.value / 86400)))
const hh = computed(() => pad(Math.floor((left.value % 86400) / 3600)))
const mm = computed(() => pad(Math.floor((left.value % 3600) / 60)))
const ss = computed(() => pad(left.value % 60))
let timer: ReturnType<typeof setInterval> | undefined

onMounted(() => {
  onScroll()
  window.addEventListener('scroll', onScroll, { passive: true })
  if (!reduceMotion) timer = setInterval(() => { left.value-- }, 1000)
})
onUnmounted(() => {
  window.removeEventListener('scroll', onScroll)
  if (raf) cancelAnimationFrame(raf)
  if (timer) clearInterval(timer)
})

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
</script>

<template>
  <div ref="root" class="landing min-h-screen relative">
    <!-- scroll progress bar -->
    <div class="progress ll-grad" :style="{ transform: `scaleX(${progress})` }" aria-hidden="true"></div>

    <!-- glow blobs that drift as you scroll -->
    <div class="blob blob-a" aria-hidden="true"></div>
    <div class="blob blob-b" aria-hidden="true"></div>

    <header class="site-header" :class="{ 'is-scrolled': scrolled }">
      <div class="max-w-5xl mx-auto px-4 py-4 flex items-center justify-between">
        <router-link to="/" class="text-xl font-extrabold flex items-center gap-2 text-white no-underline"><q-icon name="lock" class="text-accent-violet" /> LegacyLock</router-link>
        <nav class="flex items-center gap-2">
          <a href="#how" class="hidden md:inline px-3 text-sm opacity-80 hover:opacity-100">How it works</a>
          <a href="#security" class="hidden md:inline px-3 text-sm opacity-80 hover:opacity-100">Security</a>
          <a href="#faq" class="hidden md:inline px-3 text-sm opacity-80 hover:opacity-100">FAQ</a>
          <q-btn v-if="auth.isAuthenticated" no-caps label="Go to dashboard" to="/app/dashboard" class="ll-grad text-white" />
          <q-btn v-else no-caps label="Connect wallet" class="ll-grad text-white" @click="goLogin()" />
        </nav>
      </div>
    </header>

    <main class="relative">
      <!-- hero -->
      <section class="max-w-5xl mx-auto px-4 pt-14 pb-20 grid gap-12 md:grid-cols-2 items-center">
        <div>
          <div v-reveal class="chip">Built on Bitcoin Cash</div>
          <h1 v-reveal="100" class="mt-5 text-4xl md:text-5xl font-extrabold leading-tight">Your digital legacy, released only when your conditions are met.</h1>
          <p v-reveal="200" class="mt-5 text-lg opacity-75">Set aside assets for the people you choose, and decide exactly when and how they get access. Nothing moves early.</p>
          <div v-reveal="300" class="mt-8 flex flex-wrap gap-3">
            <q-btn v-if="auth.isAuthenticated" no-caps size="lg" label="Go to dashboard" to="/app/dashboard" class="ll-grad text-white" />
            <q-btn v-else no-caps size="lg" label="Connect Paytaca wallet" icon="account_balance_wallet" class="ll-grad text-white" @click="goLogin()" />
            <q-btn no-caps size="lg" outline label="See how it works" href="#how" />
          </div>
        </div>

        <!-- demo vault card: reveals, then drifts slower than the page -->
        <div v-reveal="200" class="reveal-right">
          <div class="vault ll-card p-5">
            <div class="flex items-center justify-between">
              <div class="font-bold">Your vault</div>
              <span class="badge-ok">Wallet connected</span>
            </div>
            <div class="mt-4 rounded-xl p-4" style="background:#111a3d">
              <div class="text-xs opacity-70">Next check-in due in</div>
              <div class="mt-2 grid grid-cols-4 gap-2 text-center">
                <div class="tick"><div class="num">{{ dd }}</div><div class="lbl">days</div></div>
                <div class="tick"><div class="num">{{ hh }}</div><div class="lbl">hrs</div></div>
                <div class="tick"><div class="num">{{ mm }}</div><div class="lbl">min</div></div>
                <div class="tick"><div class="num">{{ ss }}</div><div class="lbl">sec</div></div>
              </div>
            </div>
            <div class="mt-3 space-y-2">
              <div class="row"><div><div class="font-bold text-sm">Family land title</div><div class="text-xs opacity-60">Beneficiary: Maria</div></div><span class="text-xs font-bold text-blue-200">Active</span></div>
              <div class="row"><div><div class="font-bold text-sm">Bank instructions</div><div class="text-xs opacity-60">Beneficiary: Jun</div></div><span class="text-xs font-bold text-blue-200">Active</span></div>
            </div>
          </div>
        </div>
      </section>

      <!-- features: stagger in as they enter -->
      <section class="max-w-5xl mx-auto px-4 pb-16" aria-labelledby="features-h">
        <h2 id="features-h" v-reveal class="text-2xl font-bold text-center mb-8">What you can do</h2>
        <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div v-for="([icon, title, text], i) in features" :key="title" v-reveal="i * 100" class="ll-card card-hover p-5">
            <q-icon :name="icon" size="28px" class="text-accent-blue" />
            <h3 class="text-lg font-bold leading-snug mt-3 mb-1 break-words">{{ title }}</h3>
            <p class="text-sm opacity-70">{{ text }}</p>
          </div>
        </div>
      </section>

      <!-- how it works: slide in from the left -->
      <section id="how" class="max-w-3xl mx-auto px-4 pb-16" aria-labelledby="how-h">
        <h2 id="how-h" v-reveal class="text-2xl font-bold text-center mb-8">How it works</h2>
        <ol class="space-y-3">
          <li v-for="(s, i) in steps" :key="s" v-reveal="i * 120" class="reveal-left ll-card card-hover p-4 flex items-center gap-4">
            <span class="ll-grad text-white font-bold rounded-full w-8 h-8 grid place-items-center shrink-0">{{ i + 1 }}</span>
            <span>{{ s }}</span>
          </li>
        </ol>
      </section>

      <section id="security" class="max-w-5xl mx-auto px-4 pb-16" aria-labelledby="sec-h">
        <h2 id="sec-h" v-reveal class="text-2xl font-bold text-center mb-8">Built on blockchain security</h2>
        <div class="grid gap-4 md:grid-cols-3">
          <div v-for="([icon, title, text], i) in security" :key="title" v-reveal="i * 120" class="ll-card card-hover p-5">
            <q-icon :name="icon" size="28px" class="text-accent-violet" />
            <h3 class="text-lg font-bold leading-snug mt-3 mb-1">{{ title }}</h3>
            <p class="text-sm opacity-70">{{ text }}</p>
          </div>
        </div>
      </section>

      <section class="max-w-5xl mx-auto px-4 pb-16" aria-labelledby="sc-h">
        <h2 id="sc-h" v-reveal class="text-2xl font-bold text-center mb-2">The smart contract, in plain words</h2>
        <p v-reveal="100" class="text-center opacity-70 mb-8 max-w-2xl mx-auto">Your rules are written into a Bitcoin Cash contract. The network enforces them, not a company or a database.</p>
        <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div v-for="([t, d], i) in contractSteps" :key="t" v-reveal="i * 100" class="ll-card card-hover p-5">
            <div class="text-sm opacity-60">Step {{ i + 1 }}</div>
            <h3 class="text-lg font-bold leading-snug mt-1 mb-1">{{ t }}</h3>
            <p class="text-sm opacity-70">{{ d }}</p>
          </div>
        </div>
      </section>

      <section id="faq" class="max-w-3xl mx-auto px-4 pb-16" aria-labelledby="faq-h">
        <h2 id="faq-h" v-reveal class="text-2xl font-bold text-center mb-8">Frequently asked questions</h2>
        <div class="space-y-3">
          <q-expansion-item v-for="([q, a], i) in faqs" :key="q" v-reveal="i * 80" :label="q" class="ll-card" header-class="font-semibold" expand-separator>
            <div class="px-4 pb-4 text-sm opacity-80">{{ a }}</div>
          </q-expansion-item>
        </div>
      </section>
    </main>

    <footer class="border-t border-white/10 py-8 text-sm relative">
      <div class="max-w-5xl mx-auto px-4 flex flex-wrap items-center justify-between gap-3">
        <span class="font-bold flex items-center gap-2"><q-icon name="lock" class="text-accent-violet" /> LegacyLock</span>
        <nav class="flex gap-4 opacity-70"><a href="#how">How it works</a><a href="#security">Security</a><a href="#faq">FAQ</a><router-link to="/login">Log in</router-link></nav>
        <span class="opacity-50">&copy; {{ new Date().getFullYear() }} LegacyLock</span>
      </div>
    </footer>
  </div>
</template>

<style scoped>
.landing {
  --sy: 0;
  background: radial-gradient(ellipse at top, #18264f, #05070f 65%);
  overflow-x: clip; /* clip, not hidden, so the sticky header keeps working */
}

/* progress bar */
.progress {
  position: fixed; top: 0; left: 0; right: 0; height: 3px;
  transform-origin: left; z-index: 60;
}

/* sticky header that blurs after you scroll */
.site-header {
  position: sticky; top: 0; z-index: 50;
  transition: background .25s, border-color .25s, backdrop-filter .25s;
  border-bottom: 1px solid transparent;
}
.site-header.is-scrolled {
  background: rgba(5, 7, 15, .72);
  backdrop-filter: blur(12px);
  border-bottom-color: rgba(255, 255, 255, .08);
}

/* background glow, moves at a different speed than the page */
.blob { position: absolute; border-radius: 50%; filter: blur(90px); opacity: .35; pointer-events: none; }
.blob-a { width: 380px; height: 380px; left: -120px; top: 120px; background: #3b5bdb;
  transform: translateY(calc(var(--sy) * .25px)); }
.blob-b { width: 320px; height: 320px; right: -100px; top: 480px; background: #7c3aed;
  transform: translateY(calc(var(--sy) * -.12px)); }

.chip { display: inline-block; font-size: 13px; font-weight: 700; color: #b9c8ff;
  border: 1px solid #34457f; border-radius: 999px; padding: 6px 14px; background: #0f1736; }
.badge-ok { font-size: 12px; font-weight: 700; color: #4be0a4; background: #0e2a26; border-radius: 999px; padding: 5px 12px; }
.tick { background: #0a1030; border-radius: 10px; padding: 8px 0; }
.tick .num { font-size: 22px; font-weight: 800; font-variant-numeric: tabular-nums; }
.tick .lbl { font-size: 11px; opacity: .65; }
.row { display: flex; justify-content: space-between; align-items: center; background: #111a3d; border-radius: 12px; padding: 12px 14px; }

/* vault card drifts up slightly while you scroll */
.vault { transform: translateY(calc(var(--sy) * -.06px)); }

/* reveal on scroll */
.reveal { opacity: 0; transform: translateY(28px); transition: opacity .7s ease, transform .7s ease; }
.reveal.reveal-left { transform: translateX(-36px); }
.reveal.reveal-right { transform: translateX(36px); }
.reveal.is-visible { opacity: 1; transform: none; }

.card-hover { transition: transform .2s ease, border-color .2s ease; }
.card-hover:hover { transform: translateY(-4px); border-color: #4f6bd8; }

@media (prefers-reduced-motion: reduce) {
  .reveal { opacity: 1; transform: none; transition: none; }
  .card-hover, .site-header { transition: none; }
}
</style>