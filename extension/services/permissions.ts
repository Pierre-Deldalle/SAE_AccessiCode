import { browser } from 'wxt/browser';

const authentication = { data_collection: ['authenticationInfo'] } as Parameters<typeof browser.permissions.request>[0];

export async function authenticationAllowed(): Promise<boolean> {
  return !import.meta.env.FIREFOX || browser.permissions.contains(authentication);
}

export async function allowAuthentication(): Promise<boolean> {
  return !import.meta.env.FIREFOX || browser.permissions.request(authentication);
}
