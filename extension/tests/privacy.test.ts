import { describe, expect, it } from 'vitest';
import { backendAddress, cleanText, hostPermission, pageAddress } from '../utils/privacy';

describe('adresses et données du navigateur', () => {
  it('supprime les paramètres, fragments et segments sensibles avant transmission', () => {
    expect(pageAddress('https://exemple.fr/reset/abcdef012345?email=private@example.fr#xyz'))
      .toEqual({ url: 'https://exemple.fr/reset/*', canReopen: false });
    expect(pageAddress('https://exemple.fr/aide')).toEqual({ url: 'https://exemple.fr/aide', canReopen: true });
    expect(pageAddress('https://exemple.fr/document/alice%40example.fr').url).toBe('https://exemple.fr/document/*');
  });
  it('masque plusieurs catégories de données personnelles dans les extraits', () => {
    expect(cleanText('Adresse private@example.fr   /  4111 1111 1111 1111')).toBe('Adresse [masqué] / [masqué]');
  });
  it('limite les connexions HTTP aux backends locaux', () => {
    expect(() => backendAddress('http://example.fr')).toThrow();
    expect(() => backendAddress('https://a:b@example.fr')).toThrow();
    expect(() => backendAddress('https://example.fr/redirect?token=123')).toThrow();
    expect(hostPermission('http://localhost:8765')).toBe('http://localhost/*');
    expect(hostPermission('https://accessicode.example.fr')).toBe('https://accessicode.example.fr/*');
  });
});
