import { describe, expect, it } from 'vitest';
import type { Criterion, Report } from '../types';
import { csvReport, duration, matches } from '../utils/report';

const criterion: Criterion = {
  id: '8.5', title: 'Titre de page', themeId: '8', status: 'non_compliant', evaluated: true,
  method: 'automatic', evaluationMethod: 'automatic', impact: 'Un résultat', officialReference: 'https://example.fr',
  tests: [], findings: [], recommendations: ['Ajouter un titre'], particularCases: [], technicalNotes: [],
};
const filters = { theme: '', status: '', method: '', severity: '', id: '', query: '' };
describe('rapport', () => {
  it('combine la recherche et les filtres de façon cumulative', () => {
    expect(matches(criterion, { ...filters, query: 'TITRE', status: 'non_compliant' })).toBe(true);
    expect(matches(criterion, { ...filters, query: 'titre', id: '8.3' })).toBe(false);
    expect(matches(criterion, { ...filters, severity: 'review' })).toBe(false);
    const outsideScope = { ...criterion, status: null, evaluated: false };
    expect(matches(outsideScope, { ...filters, status: 'out_of_scope' })).toBe(true);
    expect(matches(outsideScope, { ...filters, status: 'not_tested' })).toBe(false);
  });
  it('exporte les limites et neutralise les valeurs interprétables par un tableur', () => {
    const report: Report = {
      id: 'id', title: '=exemple', url: 'https://example.fr', mode: 'quick', version: '4.1.2',
      startedAt: 0, finishedAt: 1000, totalCriteria: 1, evaluatedCriteria: 1, totalTests: 1, executedTests: 1,
      issues: 0, criteria: [criterion], summary: {
        compliant: 0, non_compliant: 1, not_applicable: 0, manual_review: 0, not_tested: 0, error: 0,
      },
      screenshot: null, themes: [], limitations: ['Cadres « exclus »'],
    };
    expect(csvReport(report)).toContain('"\'=exemple"');
    expect(csvReport(report)).toContain('"Cadres « exclus »"');
    expect(duration(61000)).toBe('1 min 1 s');
  });
});
