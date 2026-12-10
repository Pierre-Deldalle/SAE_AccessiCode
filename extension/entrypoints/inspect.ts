import { browser } from 'wxt/browser';
import { browserChecks } from '../services/browser-checks';
import { collect, fingerprint } from '../services/collector';

export default defineUnlistedScript(() => {
  const marker = '__accessicodeInspector';
  const world = globalThis as typeof globalThis & { [marker]?: boolean };
  if (world[marker]) return;
  world[marker] = true;
  const captures = new Map<string, Pick<Awaited<ReturnType<typeof collect>>, 'href' | 'elements' | 'current' | 'stop'>>();
  const pending = new Map<string, ReturnType<typeof setTimeout>>();
  let overlay: HTMLElement | null = null;
  let overlayTimer: ReturnType<typeof setTimeout>;

  function clear() {
    clearTimeout(overlayTimer);
    overlay?.remove();
    overlay = null;
  }

  function highlight(element: Element, message: string) {
    clear();
    element.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' });
    const r = element.getBoundingClientRect();
    overlay = document.createElement('div');
    overlay.setAttribute('data-accessicode-overlay', '');
    overlay.style.cssText = 'all:initial;position:fixed;inset:0;pointer-events:none;z-index:2147483647';
    const root = overlay.attachShadow({ mode: 'closed' });
    const outline = document.createElement('div');
    outline.style.cssText = 'position:fixed;box-sizing:border-box;border:3px solid #0153c6;'
      + 'box-shadow:0 0 0 2px #fff;border-radius:4px;pointer-events:none';
    Object.assign(outline.style, { left: `${r.x}px`, top: `${r.y}px`, width: `${r.width}px`, height: `${r.height}px` });
    const note = document.createElement('div');
    note.textContent = message;
    note.setAttribute('role', 'status');
    note.style.cssText = 'position:fixed;background:#17212b;color:#fff;padding:10px 14px;border-radius:6px;'
      + 'max-width:min(340px,90vw);font:14px/1.45 system-ui;overflow-wrap:anywhere;box-shadow:0 2px 6px #0005';
    note.style.left = `${Math.max(8, Math.min(r.x, innerWidth - 360))}px`;
    note.style.top = `${Math.max(8, Math.min(r.bottom + 10, innerHeight - 100))}px`;
    root.append(outline, note);
    document.documentElement.append(overlay);
    overlayTimer = setTimeout(clear, 6000);
  }

  function release(token: string) {
    captures.get(token)?.stop();
    clearTimeout(pending.get(token));
    pending.delete(token);
  }

  async function inspect(capture: boolean) {
    clear();
    const entry = await collect(capture);
    const { data } = entry;
    const { href, elements, current, stop } = entry;
    captures.set(data.documentToken, { href, elements, current, stop });
    pending.set(data.documentToken, setTimeout(() => release(data.documentToken), 35_000));
    if (captures.size > 6) {
      const oldest = captures.keys().next().value;
      if (oldest) { release(oldest); captures.delete(oldest); }
    }
    try {
      if (!entry.current()) {
        if (!data.limitations.includes('changed')) data.limitations.push('changed');
      } else {
        data.checks = browserChecks(data.nodes, entry.elements);
      }
    } catch {
      data.limitations.push('browser_checks');
      data.checks = [];
    }
    if (location.href !== entry.href) {
      release(data.documentToken);
      throw new Error('La page a changé pendant la collecte. Relancez l’analyse.');
    }
    if (!data.captureAllowed) release(data.documentToken);
    return data;
  }

  function handle(message: Record<string, unknown>) {
    if (message.type === 'inspect' && typeof message.capture === 'boolean') {
      return inspect(message.capture).then(data => ({ data }), (error: Error) => ({ error: error.message }));
    }
    if (message.type === 'inspect-clear') { clear(); return Promise.resolve(true); }
    if (typeof message.documentToken !== 'string' || message.documentToken.length !== 36) return;
    const entry = captures.get(message.documentToken);
    if (message.type === 'inspect-same-document') return Promise.resolve(!!entry && entry.href === location.href);
    if (message.type === 'inspect-verify') {
      return Promise.resolve(!!entry && entry.href === location.href && entry.current());
    }
    if (message.type === 'inspect-release') { release(message.documentToken); return Promise.resolve(true); }
    if (message.type !== 'inspect-locate' || typeof message.ref !== 'number'
        || !Number.isInteger(message.ref) || typeof message.message !== 'string'
        || message.message.length > 500) return;
    if (!entry || entry.href !== location.href) return Promise.resolve('La page d’origine a changé ou a été fermée.');
    const found = entry.elements.get(message.ref);
    const element = found?.element.deref();
    if (!found || !element?.isConnected || fingerprint(element) !== found.fingerprint) {
      return Promise.resolve('L’élément a changé ou a disparu depuis l’analyse.');
    }
    highlight(element, message.message);
    return Promise.resolve(true);
  }
  browser.runtime.onMessage.addListener((message, sender, reply) => {
    if (sender.id !== browser.runtime.id) return;
    if (!message || typeof message !== 'object') return;
    const response = handle(message as Record<string, unknown>);
    if (!response) return;
    void response.then(reply, () => reply({ error: 'Le document ne répond plus.' }));
    return true;
  });
});
