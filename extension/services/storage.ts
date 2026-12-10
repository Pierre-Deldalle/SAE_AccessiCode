import { browser } from 'wxt/browser';
import { active, defaultSettings, type RecordEntry, type Settings } from '../types';

const prefix = 'analysis:';
export const recordKey = (id: string) => prefix + id;
const prunable = (entry: RecordEntry) => !active(entry.job.status)
  && (entry.job.finishedAt ?? entry.job.startedAt) < Date.now() - (entry.retain ? 604_800_000 : 3_600_000);

export async function settings(): Promise<Settings> {
  const items = await browser.storage.local.get('settings');
  return { ...defaultSettings, ...(items.settings as Partial<Settings> | undefined) };
}

export async function records(): Promise<RecordEntry[]> {
  const items = await browser.storage.local.get(null);
  return Object.entries(items).filter(([key]) => key.startsWith(prefix)).map(([, item]) => item as RecordEntry)
    .filter(item => !prunable(item)).sort((a, b) => b.job.startedAt - a.job.startedAt);
}

export async function pruneRecords(): Promise<void> {
  const items = await browser.storage.local.get(null);
  const keys = Object.entries(items).filter(([key, item]) => key.startsWith(prefix) && prunable(item as RecordEntry))
    .map(([key]) => key);
  if (keys.length) await browser.storage.local.remove(keys);
}

export async function record(id: string): Promise<RecordEntry | undefined> {
  return (await browser.storage.local.get(recordKey(id)))[recordKey(id)] as RecordEntry | undefined;
}

export async function save(entry: RecordEntry): Promise<void> {
  await browser.storage.local.set({ [recordKey(entry.job.id)]: entry });
}

let client: Promise<string> | undefined;
export function clientKey(): Promise<string> {
  client ??= (async () => {
    const saved = (await browser.storage.local.get('client')).client as string | undefined;
    if (saved && /^[a-f0-9]{64}$/.test(saved)) return saved;
    const key = Array.from(crypto.getRandomValues(new Uint8Array(32)), byte => byte.toString(16).padStart(2, '0')).join('');
    await browser.storage.local.set({ client: key });
    return key;
  })().catch(error => { client = undefined; throw error; });
  return client;
}
