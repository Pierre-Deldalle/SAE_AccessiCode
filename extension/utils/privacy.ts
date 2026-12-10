const personal = /[\w.+-]+@[\w.-]+\.[a-z]{2,}|(?:\d[ .-]?){8,}|\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]){11,30}\b|\b[A-Za-z0-9_-]{32,}\b/gi;
const secretPath = /^(?:token|oauth|reset|invite|session|secret|password|payment|checkout|account|profil|compte|paiement)$/i;

export function redact(value: string): string {
  return value.replace(personal, '[masqué]');
}

export function cleanText(value: string): string {
  return redact(value.slice(0, 1200)).replace(/\s+/g, ' ').trim().slice(0, 300);
}

export function pageAddress(value: string): { url: string; canReopen: boolean } {
  const parsed = new URL(value);
  if (!['http:', 'https:'].includes(parsed.protocol)) throw new Error('Cette page du navigateur ne peut pas être analysée.');
  const segments = parsed.pathname.split('/');
  let sensitive = false;
  const path = segments.map(segment => {
    let decoded: string;
    try { decoded = decodeURIComponent(segment); } catch { decoded = segment; }
    if (sensitive || decoded !== redact(decoded) || /[@=]/.test(decoded)) return '*';
    sensitive = secretPath.test(decoded);
    return segment;
  }).join('/');
  const url = (parsed.origin + path).slice(0, 1800);
  return { url, canReopen: url === value };
}

export function backendAddress(value: string): string {
  const parsed = new URL(value.trim());
  const local = ['127.0.0.1', 'localhost'].includes(parsed.hostname);
  if ((parsed.protocol !== 'https:' && !(local && parsed.protocol === 'http:'))
      || parsed.username || parsed.password || parsed.search || parsed.hash || parsed.pathname !== '/') {
    throw new Error('Saisissez une origine HTTPS, ou une adresse HTTP locale sur 127.0.0.1 ou localhost.');
  }
  return parsed.origin;
}

export function hostPermission(value: string): string {
  const url = new URL(backendAddress(value));
  return `${url.protocol}//${url.hostname}/*`;
}
