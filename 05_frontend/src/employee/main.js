import 'bootstrap/dist/css/bootstrap.min.css'
import './employee.css'

import { createApp } from 'vue'
import EmployeeApp from './EmployeeApp.vue'
import router from './router'

createApp(EmployeeApp).use(router).mount('#app')
