import { browser } from 'wxt/browser';
import * as analyses from '../services/analysis';
import type { Mode } from '../types';

const uuid = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i;
const respond = (operation: Promise<unknown>) => operation.then(
  data => ({ ok: true, data }),
  (error: unknown) => ({ ok: false, error: error instanceof Error ? error.message : 'Action impossible.' }),
);

export default defineBackground(() => {
  const synchronize = () => { void analyses.refresh().catch(() => undefined); };
  browser.runtime.onStartup.addListener(synchronize);
  browser.runtime.onInstalled.addListener(synchronize);
  browser.alarms.onAlarm.addListener(alarm => { if (analyses.isSyncAlarm(alarm.name)) synchronize(); });
  function handle(message: Record<string, unknown>) {
    if (message.type === 'health') return respond(analyses.health());
    if (message.type === 'refresh' && message.id === undefined) return respond(analyses.refresh());
    if (message.type === 'start'
        && typeof message.tabId === 'number' && Number.isInteger(message.tabId) && message.tabId >= 0
        && (message.mode === 'full' || message.mode === 'quick')) {
      return respond(analyses.start(message.tabId, message.mode as Mode));
    }
    if (typeof message.id !== 'string' || !uuid.test(message.id)) return;
    switch (message.type) {
      case 'refresh': return respond(analyses.refresh(message.id));
      case 'cancel': return respond(analyses.cancel(message.id));
      case 'remove': return respond(analyses.remove(message.id));
      case 'report': return respond(analyses.getReport(message.id));
      case 'relaunch': return respond(analyses.relaunch(message.id));
      case 'clear-annotations': return respond(analyses.clearAnnotations(message.id));
      case 'locate':
        if (typeof message.ref === 'number' && Number.isInteger(message.ref)
            && message.ref > 0 && message.ref <= 5000 && typeof message.message === 'string') {
          return respond(analyses.locate(message.id, message.ref, message.message));
        }
    }
  }
  browser.runtime.onMessage.addListener((message, sender, reply) => {
    if (sender.id !== browser.runtime.id || !sender.url?.startsWith(browser.runtime.getURL('/'))) return;
    if (!message || typeof message !== 'object') return;
    const response = handle(message as Record<string, unknown>);
    if (!response) return;
    void response.then(reply);
    return true;
  });
});
