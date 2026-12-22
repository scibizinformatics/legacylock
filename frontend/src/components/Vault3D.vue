<script setup lang="ts">
import { ref } from 'vue'

const x = ref(-8)
const y = ref(-28)

function tilt(e: MouseEvent) {
  const r = (e.currentTarget as HTMLElement).getBoundingClientRect()
  y.value = -28 + ((e.clientX - r.left) / r.width - 0.5) * 36
  x.value = -8 - ((e.clientY - r.top) / r.height - 0.5) * 18
}
function reset() {
  x.value = -8
  y.value = -28
}
</script>

<template>
  <div class="stage" aria-hidden="true" @mousemove="tilt" @mouseleave="reset">
    <div class="base" />
    <div class="box" :style="{ transform: `rotateX(${x}deg) rotateY(${y}deg)` }">
      <div class="face back" />
      <div class="face left" />
      <div class="face right"><span class="padlock" /></div>
      <div class="face top" />
      <div class="face bottom" />
      <div class="face front">
        <div class="door" />
        <span class="hinge h1" /><span class="hinge h2" />
        <div class="wheel"><i v-for="n in 4" :key="n" :style="{ transform: `rotate(${n * 45}deg)` }" /><b /></div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.stage { position: relative; height: 380px; perspective: 900px; display: grid; place-items: center; }
.box { position: relative; width: 220px; height: 250px; transform-style: preserve-3d; transition: transform 0.2s ease-out; }
.face { position: absolute; box-sizing: border-box; border: 2px solid #5b4bd6; border-radius: 6px; background: linear-gradient(145deg, #2b2670, #131038); }
.front, .back { width: 220px; height: 250px; }
.front { transform: translateZ(80px); transform-style: preserve-3d; }
.back { transform: rotateY(180deg) translateZ(80px); }
.left, .right { width: 160px; height: 250px; left: 30px; }
.right { transform: rotateY(90deg) translateZ(110px); background: linear-gradient(145deg, #1d1954, #0c0a28); }
.left { transform: rotateY(-90deg) translateZ(110px); }
.top, .bottom { width: 220px; height: 160px; top: 45px; }
.top { transform: rotateX(90deg) translateZ(125px); background: linear-gradient(145deg, #4a40a8, #29236a); }
.bottom { transform: rotateX(-90deg) translateZ(125px); box-shadow: 0 0 50px 12px #6d4aff; }
.door { position: absolute; inset: 16px; border-radius: 10px; border: 3px solid #6f60e8; background: linear-gradient(145deg, #25205f, #100d31); transform: translateZ(8px); }
.hinge { position: absolute; right: 6px; width: 14px; height: 44px; border-radius: 5px; background: #8b7cf6; transform: translateZ(14px); }
.h1 { top: 48px; }
.h2 { bottom: 48px; }
.wheel { position: absolute; left: 54px; top: 68px; width: 108px; height: 108px; box-sizing: border-box; border: 9px solid #9b8cff; border-radius: 50%; transform: translateZ(32px); box-shadow: 0 0 24px #6d4aff; }
.wheel i { position: absolute; left: 42px; top: -8px; width: 6px; height: 106px; border-radius: 3px; background: #9b8cff; }
.wheel b { position: absolute; left: 30px; top: 30px; width: 30px; height: 30px; border-radius: 50%; background: #d3c9ff; }
.padlock { position: absolute; left: 58px; top: 70px; width: 40px; height: 32px; border: 4px solid #c4a7ff; border-radius: 7px; }
.padlock::before { content: ''; position: absolute; left: 5px; top: -26px; width: 22px; height: 22px; border: 4px solid #c4a7ff; border-bottom: 0; border-radius: 16px 16px 0 0; }
.base { position: absolute; bottom: 8px; width: 330px; height: 70px; border-radius: 50%; border: 1px solid #5b4bff; background: radial-gradient(#2a2190, transparent 70%); }
@media (prefers-reduced-motion: reduce) { .box { transition: none; } }
</style>