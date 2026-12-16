import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { Quasar, Notify, Dark } from 'quasar'
import '@quasar/extras/material-icons/material-icons.css'
import 'quasar/src/css/index.sass'
import './assets/main.css'
import App from './App.vue'
import { router } from './router'
createApp(App).use(createPinia()).use(router).use(Quasar, { plugins: { Notify, Dark }, config: { dark: true, brand: { primary: '#3b82f6', secondary: '#8b5cf6' } } }).mount('#app')
