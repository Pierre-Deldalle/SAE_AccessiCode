import { defineConfig } from 'wxt';

export default defineConfig({
  modules: ['@wxt-dev/module-vue'],
  manifest: ({ browser }) => ({
    name: 'AccessiCode',
    description: 'Analyse de l’accessibilité de la page affichée selon le RGAA.',
    permissions: ['activeTab', 'scripting', 'storage', 'alarms'],
    optional_host_permissions: ['http://127.0.0.1/*', 'http://localhost/*', 'https://*/*'],
    icons: { 16: 'icon/16.png', 32: 'icon/32.png', 48: 'icon/48.png', 128: 'icon/128.png' },
    ...(browser === 'firefox' && {
      browser_specific_settings: {
        gecko: {
          id: 'extension@accessicode.fr',
          strict_min_version: '142.0',
          data_collection_permissions: {
            required: ['websiteContent', 'browsingActivity'],
            optional: ['authenticationInfo'],
          },
        },
      },
    }),
  }),
});
