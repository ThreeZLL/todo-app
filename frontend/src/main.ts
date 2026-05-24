import './assets/styles.css'

import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'

const app = createApp(App)

// 注册 v-focus 自定义指令
app.directive('focus', {
  mounted(el) {
    el.focus()
  },
})

app.use(createPinia())

app.mount('#app')
