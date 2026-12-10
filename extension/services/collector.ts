import type { Collection, DomNode, Limitation, Rect } from '../types';
import { cleanText, pageAddress, redact } from '../utils/privacy';

const attrs = new Set(('id for headers scope role lang xml:lang dir title alt tabindex hidden type href xlink:href src '
  + 'disabled required checked multiple controls muted autoplay kind colspan rowspan autocomplete '
  + 'label placeholder open ismap usemap longdesc xmlns').split(' '));
const refs = new Set(('for headers aria-activedescendant aria-controls aria-describedby aria-details '
  + 'aria-errormessage aria-flowto aria-labelledby aria-owns').split(' '));
const urls = new Set(['href', 'xlink:href', 'src', 'longdesc']);
const skip = 'script, style, template, noscript, meta, link, base, [data-accessicode-overlay]';
const privateContent = 'input, textarea, select, option, [contenteditable]:not([contenteditable="false"]), '
  + '[role="textbox"], [role="combobox"], [role="spinbutton"], [autocomplete^="cc-"]';
const sensitivePixels = `${privateContent}, iframe, frame, object, embed, video, canvas`;
const interesting = 'a, button, input, select, textarea, label, img, svg, h1, h2, h3, h4, h5, h6, table, '
  + 'th, td, ul, ol, dl, header, nav, main, footer, iframe, audio, video, [role], [tabindex], [contenteditable], [aria-label]';

function box(rect: DOMRect | DOMRectReadOnly): Rect {
  return [rect.x, rect.y, rect.width, rect.height].map(n => Math.max(-1e6, Math.min(1e6, Math.round(n)))) as Rect;
}

export function fingerprint(element: Element): string {
  // Ne lit pas les valeurs des champs ni le contenu des éditeurs.
  const attributes = Array.from(element.attributes)
    .filter(attribute => attrs.has(attribute.name)
      || (attribute.name.startsWith('aria-') && !['aria-valuenow', 'aria-valuetext'].includes(attribute.name)))
    .map(attribute => [attribute.name, cleanText(attribute.value)]);
  const values = JSON.stringify([element.localName, attributes, cleanText(directText(element)), element.childElementCount]);
  let fingerprint = 2166136261;
  for (let index = 0; index < values.length; index++) {
    fingerprint = Math.imul(fingerprint ^ values.charCodeAt(index), 16777619);
  }
  return String(fingerprint >>> 0);
}

function directText(element: Element): string {
  if (element.closest(privateContent)) return '';
  let text = '';
  for (const child of element.childNodes) {
    if (child.nodeType === Node.TEXT_NODE) text += child.textContent?.slice(0, 1200 - text.length) || '';
    if (text.length >= 1200) break;
  }
  return text;
}

function selector(element: Element): string {
  const parts: string[] = [];
  for (let node: Element | null = element; node; node = node.parentElement) {
    const tag = node.localName.toLowerCase();
    if (!/^[a-z][a-z0-9-]{0,40}$/.test(tag)) return '';
    let index = 1;
    let visited = 0;
    for (let sibling = node.previousElementSibling; sibling; sibling = sibling.previousElementSibling) {
      if (++visited > 300) return '';
      if (sibling.localName === node.localName) index++;
    }
    parts.unshift(`${tag}:nth-of-type(${index})`);
    if (parts.length > 35) return '';
  }
  const result = parts.join(' > ');
  return result.length <= 700 ? result : '';
}

const opaqueRGB = /^rgb\(\d{1,3}, \d{1,3}, \d{1,3}\)$/;
function contrast(style: CSSStyleDeclaration, element: Element, styleOf: (el: Element) => CSSStyleDeclaration) {
  if (!opaqueRGB.test(style.color) || style.textShadow !== 'none') return;
  let background: string | undefined;
  for (let node: Element | null = element; node; node = node.parentElement) {
    const parent = styleOf(node);
    if (parent.opacity !== '1' || parent.filter !== 'none' || parent.mixBlendMode !== 'normal'
        || parent.backdropFilter !== 'none' || parent.visibility !== 'visible') return;
    if (background) continue;
    // Une image située derrière une surface opaque ne participe pas à son contraste.
    if (parent.backgroundImage !== 'none' || parent.backgroundClip === 'text') return;
    if (opaqueRGB.test(parent.backgroundColor)) background = parent.backgroundColor;
    else if (parent.backgroundColor !== 'rgba(0, 0, 0, 0)') return;
  }
  const size = parseFloat(style.fontSize);
  const weight = Number(style.fontWeight);
  if (background && size > 0 && size <= 1024 && weight >= 1 && weight <= 1000 && Number.isInteger(weight)) {
    return { color: style.color, background, size, weight };
  }
}

export interface LocatedElement { element: WeakRef<Element>; fingerprint: string }

export async function collect(capture: boolean): Promise<{
  data: Collection;
  elements: Map<number, LocatedElement>;
  href: string;
  current: () => boolean;
  stop: () => void;
}> {
  const href = location.href;
  const root = document.documentElement;
  const [width, height] = [innerWidth, innerHeight];
  const styleOf = (element: Element) => getComputedStyle(element);
  const refFor = new WeakMap<Element, number>();
  const elements = new Map<number, LocatedElement>();
  const identifiers = new Map<string, string>();
  const masks: Rect[] = [];
  const limits = new Set<Limitation>(['shadow']);
  const nodes: DomNode[] = [];
  let changed = false;
  let viewportMoved = false;
  const change = new MutationObserver(() => { changed = true; });
  change.observe(root, { subtree: true, childList: true, attributes: true, characterData: true });
  const onMove = () => { viewportMoved = true; };
  addEventListener('scroll', onMove, true);
  addEventListener('resize', onMove);
  const stop = () => {
    change.disconnect();
    removeEventListener('scroll', onMove, true);
    removeEventListener('resize', onMove);
  };
  const current = () => location.href === href && document.documentElement === root;
  const id = (value: string) => {
    if (value && !identifiers.has(value)) identifiers.set(value, `r${identifiers.size + 1}`);
    return identifiers.get(value) ?? '';
  };
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT, {
    acceptNode: node => (node as Element).matches(skip) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT,
  });
  try {
    let slice = performance.now();
    let visited = 0;
    let textBudget = 240_000;
    for (let element: Element | null = root; element; element = walker.nextNode() as Element | null) {
      if (++visited > 5000 || textBudget <= 0) {
        limits.add('truncated');
        break;
      }
      if (performance.now() - slice > 20) {
        await new Promise(resolve => setTimeout(resolve, 0));
        if (!current()) throw new Error('La page a changé pendant la collecte. Relancez l’analyse.');
        slice = performance.now();
      }
      const tag = element.localName.toLowerCase();
      const parent = element.parentElement && refFor.get(element.parentElement);
      if (!/^[a-z][a-z0-9-]{0,40}$/.test(tag) || (element !== root && !parent)) {
        limits.add('truncated');
        continue;
      }
      let depth = 1;
      for (let ancestor = element.parentElement; ancestor && depth <= 120; ancestor = ancestor.parentElement) depth++;
      if (depth > 120) { limits.add('truncated'); continue; }
      const ref = nodes.length + 1;
      const nodeAttributes: Record<string, string> = {};
      const omitText = !!element.closest(privateContent);
      for (const { name, value } of element.attributes) {
        if (!attrs.has(name) && !/^aria-[a-z][a-z-]{0,30}$/.test(name)) continue;
        if (Object.keys(nodeAttributes).length >= 70) { limits.add('truncated'); break; }
        if (name === 'aria-valuetext' || name === 'aria-valuenow' || (omitText && name === 'placeholder')) continue;
        if (name === 'id') nodeAttributes[name] = id(value);
        else if (name === 'usemap') nodeAttributes[name] = value ? '#' + id(value.replace(/^#/, '')) : '';
        else if (refs.has(name)) nodeAttributes[name] = value.trim().split(/\s+/).slice(0, 25).map(id).join(' ');
        else if (urls.has(name)) nodeAttributes[name] = value ? '#resource' : '';
        else nodeAttributes[name] = cleanText(value);
        textBudget -= nodeAttributes[name].length + name.length;
      }
      if (tag === 'iframe' || tag === 'frame') limits.add('frames');
      const raw = directText(element);
      const text = cleanText(raw);
      textBudget -= text.length;
      const measure = !!text || element.matches(interesting);
      const style = measure ? styleOf(element) : null;
      const rect = measure ? box(element.getBoundingClientRect()) : null;
      const visible = !!rect && rect[2] > 0 && rect[3] > 0 && style?.visibility === 'visible'
        && style.display !== 'none' && style.opacity !== '0';
      if (capture && (element.matches(sensitivePixels) || element.shadowRoot || tag.includes('-') || raw !== redact(raw))) {
        masks.push(box(element.getBoundingClientRect()));
      }
      const tabIndex = 'tabIndex' in element ? Number(element.tabIndex) : -1;
      nodes.push({
        ref, parent: parent || null, tag, selector: measure ? selector(element) : '', attrs: nodeAttributes,
        text, visible, tab_index: Math.min(32767, Math.max(-32768, tabIndex)), rect,
        contrast: text && visible && style ? contrast(style, element, styleOf) : undefined,
      });
      refFor.set(element, ref);
      elements.set(ref, { element: new WeakRef(element), fingerprint: fingerprint(element) });
    }
    if (!current()) throw new Error('La page a changé pendant la collecte. Relancez l’analyse.');
    if (changed || change.takeRecords().length) limits.add('changed');
    return {
      data: {
        ...pageAddress(href), title: cleanText(document.title), documentToken: crypto.randomUUID(), nodes, checks: [],
        limitations: [...limits], masks, viewport: [width, height], captureAllowed: capture && !limits.has('truncated'),
      },
      href, elements,
      current: () => {
        changed ||= change.takeRecords().length > 0;
        return current() && !changed && !viewportMoved;
      },
      stop,
    };
  } catch (error) {
    stop();
    throw error;
  }
}
