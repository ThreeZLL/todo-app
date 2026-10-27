import './assets/styles.css'
import './assets/workspace-ui.css'
import './assets/workspace-rollout.css'

import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import router from './router'
import { permissionDirective } from './directives/permission'

const app = createApp(App)

// 注册自定义指令
app.directive('focus', {
  mounted(el) {
    el.focus()
  },
})
app.directive('permission', permissionDirective)

app.use(createPinia())
app.use(router)

app.mount('#app')
