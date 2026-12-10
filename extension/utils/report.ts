import type { Criterion, Report } from '../types';

export function duration(ms: number): string {
  const seconds = Math.max(0, Math.floor(ms / 1000));
  const entries = [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60];
  if (entries[0]) return `${entries[0]} h ${entries[1]} min`;
  if (entries[1]) return `${entries[1]} min ${entries[2]} s`;
  return `${entries[2]} s`;
}

export function matches(criterion: Criterion, filters: {
  theme: string; status: string; method: string; severity: string; id: string; query: string;
}): boolean {
  const query = filters.query.trim().toLocaleLowerCase('fr');
  return (!filters.theme || criterion.themeId === filters.theme)
    && (!filters.status || (criterion.status ?? 'out_of_scope') === filters.status)
    && (!filters.method || criterion.evaluationMethod === filters.method)
    && (!filters.id || criterion.id === filters.id.trim())
    && (!filters.severity || criterion.findings.some(finding => finding.severity === filters.severity))
    && (!query || [criterion.id, criterion.title, criterion.impact, ...criterion.recommendations,
      ...criterion.findings.map(finding => finding.message)].some(text => text.toLocaleLowerCase('fr').includes(query)));
}

const csvCell = (value: string | number) => {
  const text = String(value);
  const safe = /^[\s]*[=+@-]|^[\t\r\n]/.test(text) ? "'" + text : text;
  return '"' + safe.replaceAll('"', '""') + '"';
};

export function csvReport(report: Report): string {
  const columns = ['Analyse', 'URL', 'Titre', 'RGAA', 'Mode', 'Critère', 'Intitulé', 'Statut', 'Méthode', 'Tests',
    'Preuves et anomalies', 'Recommandations', 'Limites'];
  const rows = report.criteria.map(criterion => [
    report.id, report.url, report.title, report.version, report.mode, criterion.id, criterion.title,
    criterion.status ?? 'Hors périmètre', criterion.evaluationMethod, JSON.stringify(criterion.tests),
    JSON.stringify(criterion.findings), criterion.recommendations.join(' | '), report.limitations.join(' | '),
  ]);
  return '\uFEFF' + [columns, ...rows].map(row => row.map(csvCell).join(';')).join('\r\n');
}

export function download(content: string, name: string, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
