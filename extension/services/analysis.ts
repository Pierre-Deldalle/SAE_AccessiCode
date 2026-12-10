import { browser } from 'wxt/browser';
import { active, stages, type Collection, type Job, type Mode, type RecordEntry, type Snapshot } from '../types';
import { hostPermission, pageAddress } from '../utils/privacy';
import { api, ApiError } from './api';
import { captureViewport } from './capture';
import { authenticationAllowed } from './permissions';
import { clientKey, pruneRecords, record, recordKey, records, save, settings } from './storage';

const alarmName = 'accessicode-sync';
const streams = new Map<string, AbortController>();
const starting = new Map<number, string>();
const locks = new Map<string, Promise<unknown>>();
const orphans = new Set<string>();

function serialized<T>(id: string, operation: () => Promise<T>): Promise<T> {
  const current = (locks.get(id) ?? Promise.resolve()).catch(() => undefined).then(operation);
  locks.set(id, current);
  return current.finally(() => { if (locks.get(id) === current) locks.delete(id); });
}

async function connection(backend: string) {
  if (!await browser.permissions.contains({ origins: [hostPermission(backend)] })) {
    throw new ApiError('Autorisez l’accès au backend dans les paramètres.', 403);
  }
  const config = await settings();
  const token = config.backend === backend ? config.token : '';
  if (token && !await authenticationAllowed()) {
    throw new ApiError('Autorisez l’envoi du jeton dans les paramètres AccessiCode.', 403);
  }
  return api(backend, await clientKey(), token);
}

export const reportUrl = (id: string) => `${browser.runtime.getURL('/report.html')}?id=${id}`;

function localJob(id: string): Job {
  return {
    id, status: 'collecting', stage: 'collection', revision: -1, progress: null,
    startedAt: Date.now(), finishedAt: null, message: 'Collecte du DOM de l’onglet.',
    totalTests: 0, completedTests: 0, executedTests: 0, evaluatedCriteria: 0, issues: 0,
    steps: Object.fromEntries(Object.keys(stages).map(stage => [stage, {
      status: stage === 'initialization' ? 'done' : stage === 'collection' ? 'running' : 'waiting', message: '',
    }])) as Job['steps'],
  };
}

async function failLocal(id: string, message: string, status: 'failed' | 'cancelled' | 'expired' = 'failed') {
  await serialized(id, async () => {
    const entry = await record(id);
    if (!entry || !active(entry.job.status)) return;
    entry.job.steps[entry.job.stage] = { status: status === 'cancelled' ? 'skipped' : 'error', message };
    entry.job = { ...entry.job, status, message, finishedAt: Date.now(), progress: null };
    await save(entry);
  });
}

async function accept(job: Job) {
  await serialized(job.id, async () => {
    const entry = await record(job.id);
    if (!entry || job.revision < entry.job.revision || (!active(entry.job.status) && entry.job.status !== job.status)) return;
    if (job.revision > entry.job.revision || entry.connection) {
      entry.job = job;
      delete entry.connection;
      await save(entry);
    }
    if (job.status === 'completed' && entry.autoOpen && !entry.opened) {
      // Persister avant l’appel pour éviter une seconde ouverture après le réveil du worker.
      entry.opened = true;
      await save(entry);
      try { await browser.tabs.create({ url: reportUrl(job.id) }); }
      catch {
        entry.opened = false;
        await save(entry);
      }
    }
  });
}

function follow(entry: RecordEntry) {
  const id = entry.job.id;
  if (!active(entry.job.status) || entry.job.status === 'collecting' || streams.has(id)) return;
  const controller = new AbortController();
  streams.set(id, controller);
  const timeout = setTimeout(() => controller.abort(), 37_000);
  void (async () => {
    try {
      const client = await connection(entry.backend);
      await client.follow(id, entry.job.revision, job => job.id === id ? accept(job) : Promise.resolve(), controller.signal);
    } catch { /* Les alarmes et le popup reprennent la progression par GET. */ }
    finally { clearTimeout(timeout); streams.delete(id); }
  })();
}

async function ensureAlarm() {
  if (!await browser.alarms.get(alarmName)) await browser.alarms.create(alarmName, { periodInMinutes: 0.5 });
}

async function synchronize(entry: RecordEntry) {
  const { job, backend } = entry;
  if (!active(job.status)) {
    if (job.status === 'completed' && entry.autoOpen && !entry.opened) await accept(job);
    return;
  }
  if (starting.get(entry.tabId) === job.id) return;
  try {
    const client = await connection(backend);
    const latest = await client.status(job.id);
    await accept(latest);
    orphans.delete(job.id);
    follow({ ...entry, job: latest });
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      if (job.status !== 'collecting' || Date.now() - job.startedAt > 75_000) {
        await failLocal(job.id, job.status === 'collecting'
          ? 'Collecte interrompue. Relancez l’analyse depuis l’onglet d’origine.' : 'Cette analyse a expiré.', 'expired');
      }
      return;
    }
    if (Date.now() - job.startedAt > 960_000) {
      await failLocal(job.id, 'La connexion n’a pas pu être rétablie avant l’expiration de l’analyse.', 'expired');
      return;
    }
    await serialized(job.id, async () => {
      const current = await record(job.id);
      if (!current || !active(current.job.status)) return;
      current.connection = error instanceof Error ? error.message : 'Connexion au backend interrompue.';
      await save(current);
    });
  }
}

export async function refresh(id?: string) {
  await ensureAlarm();
  await pruneRecords();
  const entries = id ? [await record(id)].filter((value): value is RecordEntry => !!value) : await records();
  await Promise.allSettled(entries.map(synchronize));
}

async function execute(entry: RecordEntry, source: string, wantsScreenshot: boolean) {
  const { job: { id }, tabId, windowId } = entry;
  const stillActive = async () => (await record(id))?.job.status === 'collecting';
  try {
    const client = await connection(entry.backend);
    const health = await client.health();
    if (health.apiVersion !== 1) throw new Error('Version de l’API AccessiCode incompatible.');
    const tab = await browser.tabs.get(tabId);
    if (tab.url !== source) throw new Error('La page a changé avant la collecte. Relancez l’analyse.');
    try {
      await browser.scripting.executeScript({ target: { tabId }, files: ['/inspect.js'] });
    } catch {
      throw new Error('Le navigateur refuse l’accès à cette page. Rouvrez l’extension depuis un onglet web autorisé.');
    }
    if (!await stillActive()) return;
    const result = await browser.tabs.sendMessage(tabId, { type: 'inspect', capture: wantsScreenshot }, { frameId: 0 }) as {
      data?: Collection; error?: string;
    };
    if (!result?.data) throw new Error(result?.error || 'Impossible de collecter le DOM de la page.');
    const data = result.data;
    if ((await browser.tabs.get(tabId)).url !== source) throw new Error('La page a changé pendant la collecte.');
    let screenshot: string | undefined;
    if (wantsScreenshot) {
      try { screenshot = await captureViewport(windowId, tabId, data); }
      catch { data.limitations.push('screenshot'); }
      finally {
        await browser.tabs.sendMessage(tabId, { type: 'inspect-release', documentToken: data.documentToken }, { frameId: 0 })
          .catch(() => undefined);
      }
    }
    const { documentToken, url, title, canReopen, nodes, checks, limitations, viewport } = data;
    await serialized(id, async () => {
      const current = await record(id);
      if (current?.job.status === 'collecting') {
        await save({ ...current, documentToken, url, title, canReopen });
      }
    });
    if (!await stillActive()) return;
    const snapshot: Snapshot = {
      id, url, title, nodes, checks, limitations: [...new Set(limitations)], viewport,
      mode: entry.mode, retain: entry.retain, collection_ms: Math.min(75_000, Math.max(0, Date.now() - entry.job.startedAt)),
      screenshot,
    };
    const job = await client.start(snapshot);
    if (!await stillActive()) {
      if ((await record(id))?.job.status === 'cancelled') await client.cancel(id);
      else await client.remove(id);
      return;
    }
    await accept(job);
    follow({ ...entry, job });
  } catch (error) {
    if (error instanceof ApiError && error.status === 0 && (await record(id))?.documentToken) {
      // Une réponse POST perdue peut cacher une analyse déjà démarrée côté serveur.
      orphans.add(id);
      await serialized(id, async () => {
        const current = await record(id);
        if (current?.job.status === 'collecting') await save({ ...current, connection: error.message });
      });
    } else {
      await failLocal(id, error instanceof Error ? error.message : 'Erreur pendant la collecte.');
    }
  } finally { starting.delete(tabId); }
}

export async function start(tabId: number, requested: Mode) {
  const [config, tab, entries] = await Promise.all([settings(), browser.tabs.get(tabId), records()]);
  if (!tab.url) throw new Error('Accès à l’onglet refusé. Ouvrez l’extension depuis la page à analyser.');
  const { url, canReopen } = pageAddress(tab.url);
  const existing = entries.find(item => item.tabId === tabId && active(item.job.status));
  if (existing) return existing.job.id;
  const inFlight = starting.get(tabId);
  if (inFlight) return inFlight;
  const id = crypto.randomUUID();
  starting.set(tabId, id);
  const entry: RecordEntry = {
    job: localJob(id), backend: config.backend, tabId, windowId: tab.windowId!, url, title: '',
    mode: config.ai ? requested : 'quick', retain: config.retain, autoOpen: config.autoOpen, canReopen,
  };
  try {
    await save(entry);
    await ensureAlarm();
  } catch (error) { starting.delete(tabId); throw error; }
  void execute(entry, tab.url, config.screenshot && entry.mode === 'full');
  return id;
}

export async function cancel(id: string) {
  const entry = await record(id);
  if (!entry || !active(entry.job.status)) return;
  if (entry.job.status === 'collecting' && starting.get(entry.tabId) === id && !entry.documentToken) {
    await failLocal(id, 'Analyse annulée.', 'cancelled');
    return;
  }
  if (entry.job.status === 'collecting') {
    // Le POST peut être en cours ou sa réponse perdue. Seul un 404 permet le repli local.
    const client = await connection(entry.backend);
    try { await accept(await client.cancel(id)); }
    catch (error) {
      if (!(error instanceof ApiError) || error.status !== 404) throw error;
      await failLocal(id, 'Analyse annulée.', 'cancelled');
    }
    return;
  }
  await accept(await (await connection(entry.backend)).cancel(id));
}

export async function remove(id: string) {
  await serialized(id, async () => {
    const entry = await record(id);
    if (!entry) return;
    streams.get(id)?.abort();
    if (entry.job.revision >= 0 || entry.documentToken || orphans.has(id)) {
      await (await connection(entry.backend)).remove(id);
    }
    orphans.delete(id);
    await browser.storage.local.remove(recordKey(id));
  });
}

export async function getReport(id: string) {
  const entry = await record(id);
  if (!entry) throw new Error('Ce rapport a expiré ou a été supprimé.');
  return (await connection(entry.backend)).report(id);
}

export async function health() {
  const config = await settings();
  return (await connection(config.backend)).health();
}

export async function locate(id: string, ref: number, message: string) {
  const entry = await record(id);
  if (!entry?.documentToken) throw new Error('La page d’origine n’est plus disponible.');
  try {
    const tab = await browser.tabs.get(entry.tabId);
    const same = await browser.tabs.sendMessage(entry.tabId, {
      type: 'inspect-same-document', documentToken: entry.documentToken,
    }, { frameId: 0 });
    if (!same) throw new ApiError('La page d’origine a changé ou a été fermée.');
    if (tab.windowId !== undefined) await browser.windows.update(tab.windowId, { focused: true });
    await browser.tabs.update(entry.tabId, { active: true });
    const response = await browser.tabs.sendMessage(entry.tabId, {
      type: 'inspect-locate', documentToken: entry.documentToken, ref, message: message.slice(0, 500),
    }, { frameId: 0 });
    if (response === true) return;
    if (typeof response === 'string') throw new ApiError(response);
  } catch (error) { if (error instanceof ApiError) throw error; }
  throw new Error('L’onglet d’origine a changé ou a été fermé.');
}

export async function clearAnnotations(id: string) {
  const entry = await record(id);
  if (entry) await browser.tabs.sendMessage(entry.tabId, { type: 'inspect-clear' }, { frameId: 0 }).catch(() => undefined);
}

export async function relaunch(id: string) {
  const entry = await record(id);
  if (!entry) throw new Error('Analyse introuvable.');
  const tab = await browser.tabs.get(entry.tabId).catch(() => undefined);
  if (tab?.id !== undefined && tab.url && pageAddress(tab.url).url === entry.url) {
    await browser.tabs.update(tab.id, { active: true });
    // Une activation du popup peut être nécessaire pour renouveler la permission activeTab.
    if (entry.documentToken) {
      const original = await browser.tabs.sendMessage(tab.id, {
        type: 'inspect-same-document', documentToken: entry.documentToken,
      }, { frameId: 0 }).catch(() => false);
      if (original) return start(tab.id, entry.mode);
    }
    if (entry.canReopen && tab.url === entry.url) return start(tab.id, entry.mode);
    throw new Error('Ouvrez le popup AccessiCode dans l’onglet d’origine pour relancer cette page.');
  }
  if (entry.canReopen) {
    await browser.tabs.create({ url: entry.url });
    return null;
  }
  throw new Error('Rouvrez la page d’origine puis lancez l’analyse depuis le popup.');
}

export function isSyncAlarm(name: string) { return name === alarmName; }
