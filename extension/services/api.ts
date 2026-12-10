import type { Job, Report, Snapshot } from '../types';

export class ApiError extends Error {
  constructor(message: string, public readonly status = 0) { super(message); }
}

const retryable = (error: unknown) => error instanceof ApiError && error.status === 0;
const service = (backend: string) => `${backend}/api/extension`;
const jobPath = (id: string) => `/analyses/${encodeURIComponent(id)}`;

export function api(backend: string, key: string, token: string) {
  async function request(path: string, init?: RequestInit): Promise<Response> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 8_000);
    try {
      return await fetch(service(backend) + path, {
        ...init, signal: controller.signal, credentials: 'omit', redirect: 'error', cache: 'no-store',
        headers: {
          'X-AccessiCode-Client': key,
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
          ...init?.headers,
        },
      });
    } catch {
      throw new ApiError('Connexion au backend interrompue. Vérifiez le service AccessiCode et réessayez.');
    } finally { clearTimeout(timer); }
  }

  async function json<T>(path: string, init?: RequestInit): Promise<T> {
    const response = await request(path, init);
    if (!response.ok) {
      const body = await response.json().catch(() => null);
      throw new ApiError(body?.message ?? (response.status === 413 ? 'La collecte dépasse la taille maximale.'
        : `Erreur du backend (HTTP ${response.status}).`), response.status);
    }
    try { return await response.json() as T; }
    catch { throw new ApiError('Le backend a renvoyé une réponse illisible.', 502); }
  }

  async function follow(id: string, revision: number, onProgress: (job: Job) => Promise<void>, signal: AbortSignal): Promise<void> {
    const response = await fetch(service(backend) + jobPath(id) + '/events', {
      signal, credentials: 'omit', redirect: 'error', cache: 'no-store',
      headers: { 'X-AccessiCode-Client': key, 'Last-Event-ID': String(revision),
        ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    });
    if (!response.ok || !response.body) throw new ApiError('Flux de progression indisponible.', response.status);
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let remaining = '';
    try {
      while (!signal.aborted) {
        const { done, value } = await reader.read();
        if (done) return;
        const events = (remaining + value).split('\n\n');
        remaining = events.pop() ?? '';
        if (remaining.length > 64_000) throw new ApiError('Événement de progression trop volumineux.');
        for (const event of events) {
          const data = event.split('\n').find(line => line.startsWith('data: '));
          if (data) await onProgress(JSON.parse(data.slice(6)) as Job);
        }
      }
    } finally { await reader.cancel().catch(() => undefined); }
  }

  return {
    health: () => json<{ service: string; version: string; apiVersion: number }>('/health'),
    async start(snapshot: Snapshot) {
      const init = { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(snapshot) };
      try { return await json<Job>('/analyses', init); }
      catch (error) { if (!retryable(error)) throw error; return json<Job>('/analyses', init); }
    },
    status: (id: string) => json<Job>(jobPath(id)),
    follow,
    report: (id: string) => json<Report>(jobPath(id) + '/report'),
    cancel: (id: string) => json<Job>(jobPath(id) + '/cancel', { method: 'POST' }),
    async remove(id: string) {
      const response = await request(jobPath(id), { method: 'DELETE' });
      if (!response.ok && response.status !== 404) throw new ApiError('Suppression impossible sur le backend.', response.status);
    },
  };
}
