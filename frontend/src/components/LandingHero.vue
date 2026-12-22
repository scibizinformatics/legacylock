<script setup lang="ts">
import Vault3D from './Vault3D.vue'
import { useAuthStore } from '@/stores'

const auth = useAuthStore()

const features = [
  ['lock', 'You’re in control', 'You set the rules. You decide the conditions.'],
  ['calendar_month', 'Conditional access', 'Assets are released only when your conditions are met.'],
  ['group', 'Trusted for your people', 'Choose who gets access and how they receive it.'],
  ['shield', 'Secure & transparent', 'Built on Bitcoin Cash for security, transparency, and low fees.'],
]

function seeHow() {
  document.getElementById('how')?.scrollIntoView({ behavior: 'smooth' })
}
</script>

<template>
  <section class="hero">
    <div class="top">
      <div>
        <span class="badge"><b>₿</b> Built on Bitcoin Cash</span>
        <h1>Your digital legacy, released only when <span>your conditions are met.</span></h1>
        <p class="lead">
          Set aside assets for the people you choose, and decide exactly when and how they get
          access. Nothing moves early.
        </p>
        <div class="actions">
          <router-link v-if="auth.isAuthenticated" to="/app/dashboard" class="btn primary">Go to dashboard →</router-link>
          <router-link v-else to="/login" class="btn primary">Connect Paytaca wallet →</router-link>
          <button type="button" class="btn ghost" @click="seeHow">▷ See how it works</button>
        </div>
      </div>

      <div class="art" aria-hidden="true">
        <Vault3D />
        <div class="chip c1"><q-icon name="verified_user" size="28px" />Secure</div>
        <div class="chip c2"><q-icon name="group" size="28px" />For your loved ones</div>
        <div class="chip c3"><q-icon name="schedule" size="28px" />Time-based release</div>
      </div>
    </div>

    <div class="features">
      <div v-for="[icon, title, text] in features" :key="title" class="feature">
        <div class="ico"><q-icon :name="icon ?? ''" size="28px" /></div>
        <div>
          <h3>{{ title }}</h3>
          <p>{{ text }}</p>
        </div>
      </div>
    </div>

    <p class="tagline"><q-icon name="verified_user" size="24px" /> Your legacy. Your rules. Their future.</p>
  </section>
</template>

<style scoped>
.hero { max-width: 1200px; margin: 0 auto; padding: 40px 20px; color: #fff; }
.top { display: grid; grid-template-columns: 1.15fr 1fr; gap: 32px; align-items: center; }
.badge { display: inline-flex; gap: 10px; align-items: center; padding: 8px 18px; border: 1px solid #4b3fb0; border-radius: 30px; }
.badge b { width: 22px; height: 22px; display: grid; place-items: center; border-radius: 50%; background: #6d4aff; }
h1 { font-size: clamp(2.2rem, 4.6vw, 4rem); line-height: 1.1; font-weight: 800; margin: 28px 0 24px; letter-spacing: -0.02em; }
h1 span { display: block; background: linear-gradient(90deg, #b069ff, #5aa9ff); -webkit-background-clip: text; background-clip: text; color: transparent; }
.lead { font-size: 1.15rem; line-height: 1.6; color: #c9cbe8; max-width: 600px; }
.actions { display: flex; flex-wrap: wrap; gap: 18px; margin-top: 32px; }
.btn { min-height: 60px; padding: 0 30px; display: inline-flex; align-items: center; border-radius: 8px; font-size: 1.1rem; font-weight: 600; color: #fff; text-decoration: none; cursor: pointer; }
.primary { background: linear-gradient(90deg, #9333ea, #4361ff); border: 0; }
.ghost { background: transparent; border: 1px solid #6d4aff; }
.art { position: relative; }
.chip { position: absolute; pointer-events: none; width: 104px; display: flex; flex-direction: column; align-items: center; gap: 6px; padding: 12px 8px; text-align: center; font-size: 0.85rem; border: 1px solid #3b3590; border-radius: 12px; background: rgba(20, 18, 60, 0.85); }
.chip .q-icon, .ico, .tagline .q-icon { color: #a78bfa; }
.c1 { left: 0; top: 12%; }
.c2 { right: 0; top: 46%; }
.c3 { left: 0; bottom: 14%; }
.features { display: grid; grid-template-columns: repeat(4, 1fr); margin-top: 48px; padding: 28px 8px; border: 1px solid #262462; border-radius: 18px; background: rgba(18, 16, 56, 0.6); }
.feature { display: flex; gap: 16px; padding: 0 18px; }
.feature + .feature { border-left: 1px solid #262462; }
.ico { flex: 0 0 56px; height: 56px; display: grid; place-items: center; border-radius: 12px; background: #1b1852; }
.feature h3 { font-size: 1rem; line-height: 1.4; font-weight: 700; margin: 0 0 6px; }
.feature p { margin: 0; font-size: 0.9rem; color: #c9cbe8; }
.tagline { display: flex; justify-content: center; gap: 12px; margin-top: 32px; color: #a9abd0; font-size: 1.1rem; }

@media (max-width: 900px) {
  .top { grid-template-columns: 1fr; }
  .features { grid-template-columns: 1fr; gap: 20px; }
  .feature + .feature { border-left: 0; }
}
</style>