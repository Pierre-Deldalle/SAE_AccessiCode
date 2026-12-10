import { browser } from 'wxt/browser';
import { settings } from './storage';

export function watchTheme() {
  const media = matchMedia('(prefers-color-scheme: dark)');
  async function apply() {
    const { theme } = await settings();
    document.documentElement.dataset.theme = theme === 'system' ? media.matches ? 'dark' : 'light' : theme;
  }
  void apply();
  media.addEventListener('change', apply);
  browser.storage.onChanged.addListener(changes => { if ('settings' in changes) void apply(); });
}
