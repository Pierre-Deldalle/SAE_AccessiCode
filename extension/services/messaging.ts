import { browser } from 'wxt/browser';
import type { Mode } from '../types';

type Message =
  | { type: 'health' }
  | { type: 'start'; tabId: number; mode: Mode }
  | { type: 'refresh'; id?: string }
  | { type: 'cancel' | 'remove' | 'report' | 'relaunch' | 'clear-annotations'; id: string }
  | { type: 'locate'; id: string; ref: number; message: string };

export async function send<T = void>(message: Message): Promise<T> {
  const answer = await browser.runtime.sendMessage(message);
  if (!answer?.ok) throw new Error(answer?.error || 'Le service de l’extension ne répond pas.');
  return answer.data as T;
}

export const errorMessage = (error: unknown) => error instanceof Error ? error.message : 'Action impossible.';
