import { aria } from 'aria-query';
import type { Collection, DomNode, Rule } from '../types';
import type { LocatedElement } from './collector';

type Check = Collection['checks'][number];
const definitions = new Map(aria.entries().map(([name, value]) => [String(name), value] as const));

function invalidValue(attribute: string, value: string): boolean {
  const definition = definitions.get(attribute);
  if (!definition || value === '') return false;
  switch (definition.type) {
    case 'boolean': return !['true', 'false'].includes(value);
    case 'tristate': return !['true', 'false', 'mixed', 'undefined'].includes(value);
    case 'integer': return !/^[+-]?\d+$/.test(value);
    case 'number': return !/^[-+]?(?:\d+(?:\.\d+)?|\.\d+)$/.test(value);
    case 'token':
    case 'tokenlist': {
      if (!('values' in definition) || !Array.isArray(definition.values)) return false;
      const allowed = new Set(definition.values.map(String));
      const tokens = definition.type === 'tokenlist' ? value.split(/\s+/) : [value];
      return tokens.some(token => !allowed.has(token));
    }
    default: return false;
  }
}

function emptyNativeButton(node: DomNode, element: Element | undefined): boolean {
  if (node.tag !== 'button' || !node.visible || !element || node.attrs.role || node.attrs['aria-hidden'] === 'true'
      || element.closest('[aria-hidden="true"]') || node.attrs['aria-label'] || node.attrs['aria-labelledby']
      || node.attrs.title || node.text || element.childElementCount > 0) return false;
  // Les pseudo-éléments peuvent contribuer au nom accessible.
  return ['::before', '::after'].every(pseudo => ['', 'none', 'normal', '""', "''"].includes(
    getComputedStyle(element, pseudo).content,
  ));
}

export function browserChecks(nodes: DomNode[], elements: Map<number, LocatedElement>): Check[] {
  const findings: Check[] = [];
  const ids = new Map<string, number>();
  const references = new Set<string>();
  const idReferences = ['for', 'headers', 'aria-labelledby', 'aria-describedby', 'aria-owns',
    'aria-controls', 'aria-activedescendant', 'aria-details', 'aria-errormessage', 'aria-flowto'];
  for (const node of nodes) {
    if (node.attrs.id) ids.set(node.attrs.id, (ids.get(node.attrs.id) ?? 0) + 1);
    for (const attribute of idReferences) {
      for (const id of node.attrs[attribute]?.split(' ') ?? []) references.add(id);
    }
  }
  function add(rule: Rule, ref: number, attribute?: string) {
    if (findings.length < 100) findings.push({ rule, ref, attribute });
  }
  for (const node of nodes) {
    const element = elements.get(node.ref)?.element.deref();
    if (emptyNativeButton(node, element)) add('button-name', node.ref);
    const id = node.attrs.id;
    if (id && (ids.get(id) ?? 0) > 1 && references.has(id)) add('duplicate-id-aria', node.ref, 'id');
    for (const [attribute, value] of Object.entries(node.attrs)) {
      if (!attribute.startsWith('aria-')) continue;
      if (!definitions.has(attribute)) add('aria-valid-attr', node.ref, attribute);
      else if (invalidValue(attribute, value)) add('aria-valid-attr-value', node.ref, attribute);
    }
  }
  return findings;
}
