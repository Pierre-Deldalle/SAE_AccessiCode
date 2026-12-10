import { createApp } from 'vue';
import { watchTheme } from '../../services/theme';
import '../../assets/app.css';
import App from './Options.vue';

watchTheme();
createApp(App).mount('#app');
