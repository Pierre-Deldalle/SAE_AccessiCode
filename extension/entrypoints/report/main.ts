import { createApp } from 'vue';
import { watchTheme } from '../../services/theme';
import '../../assets/app.css';
import App from './Report.vue';

watchTheme();
createApp(App).mount('#app');
