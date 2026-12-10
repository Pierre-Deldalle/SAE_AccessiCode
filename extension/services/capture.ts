import { browser } from 'wxt/browser';
import type { Collection } from '../types';

export async function captureViewport(windowId: number, tabId: number, source: Collection): Promise<string> {
  if (!source.captureAllowed) throw new Error('Collecte partielle');
  let switched = false;
  const onActivated = (info: { tabId: number; windowId: number }) => {
    if (info.windowId === windowId && info.tabId !== tabId) switched = true;
  };
  const verify = async () => {
    const [active] = await browser.tabs.query({ windowId, active: true });
    const valid = await browser.tabs.sendMessage(tabId, {
      type: 'inspect-verify', documentToken: source.documentToken,
    }, { frameId: 0 });
    if (!valid || active?.id !== tabId || switched) throw new Error('La page ou l’onglet a changé');
  };
  browser.tabs.onActivated.addListener(onActivated);
  try {
    await verify();
    const capture = await browser.tabs.captureVisibleTab(windowId, { format: 'png' });
    await verify();
    const image = await createImageBitmap(await (await fetch(capture)).blob());
    try {
      const [viewportWidth, viewportHeight] = source.viewport;
      if (Math.abs(image.width / image.height - viewportWidth / viewportHeight) > 0.06) {
        throw new Error('Dimensions du viewport modifiées');
      }
      const ratio = Math.min(1, 1500 / image.width, 1100 / image.height);
      const canvas = new OffscreenCanvas(Math.round(image.width * ratio), Math.round(image.height * ratio));
      const context = canvas.getContext('2d');
      if (!context) throw new Error('Masquage indisponible');
      context.drawImage(image, 0, 0, canvas.width, canvas.height);
      context.fillStyle = '#17212b';
      for (const [x, y, width, height] of source.masks) {
        const scaleX = canvas.width / viewportWidth;
        const scaleY = canvas.height / viewportHeight;
        context.fillRect(Math.floor(x * scaleX) - 4, Math.floor(y * scaleY) - 4,
          Math.ceil(width * scaleX) + 8, Math.ceil(height * scaleY) + 8);
      }
      const output = await canvas.convertToBlob({ type: 'image/jpeg', quality: 0.78 });
      if (output.type !== 'image/jpeg' || output.size > 1_100_000) throw new Error('Capture JPEG indisponible');
      const bytes = new Uint8Array(await output.arrayBuffer());
      let raw = '';
      for (let offset = 0; offset < bytes.length; offset += 16_384) {
        raw += String.fromCharCode(...bytes.subarray(offset, offset + 16_384));
      }
      return btoa(raw);
    } finally { image.close(); }
  } finally { browser.tabs.onActivated.removeListener(onActivated); }
}
