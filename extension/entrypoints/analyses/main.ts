import { createApp } from 'vue';
import { watchTheme } from '../../services/theme';
import '../../assets/app.css';
import App from './History.vue';

watchTheme();
createApp(App).mount('#app');
