export const stages = {
  initialization: 'Initialisation',
  collection: 'Collecte de la page',
  automatic: 'Tests automatisés',
  visual: 'Analyse visuelle',
  semantic: 'Analyse sémantique',
  consolidation: 'Consolidation',
  report: 'Génération du rapport',
} as const;

export type Stage = keyof typeof stages;
export type StepStatus = 'waiting' | 'running' | 'done' | 'skipped' | 'error';
export type JobStatus = 'collecting' | 'queued' | 'running' | 'completed' | 'cancelled' | 'expired' | 'failed';
export const active = (status: JobStatus): boolean => ['collecting', 'queued', 'running'].includes(status);
export type Mode = 'quick' | 'full';
export const statuses = {
  compliant: 'Conforme',
  non_compliant: 'Non conforme',
  not_applicable: 'Non applicable',
  manual_review: 'À vérifier',
  not_tested: 'Non testé · données manquantes',
  error: 'Erreur',
} as const;
export type CriterionStatus = keyof typeof statuses;
export const methods = { automatic: 'Automatique', ai: 'Assistée par IA', manual: 'Manuelle', hybrid: 'Hybride' } as const;
export const jobLabels: Record<JobStatus, string> = {
  collecting: 'Collecte en cours', queued: 'En file d’attente', running: 'En cours',
  completed: 'Terminée', cancelled: 'Annulée', expired: 'Expirée', failed: 'Échec',
};
export type Summary = Record<CriterionStatus, number>;

export interface Job {
  id: string;
  status: JobStatus;
  stage: Stage;
  revision: number;
  message: string;
  steps: Record<Stage, { status: StepStatus; message: string }>;
  startedAt: number;
  finishedAt: number | null;
  progress: number | null;
  completedTests: number;
  executedTests: number;
  totalTests: number;
  evaluatedCriteria: number;
  issues: number;
  summary?: Summary;
}

export interface RecordEntry {
  job: Job;
  backend: string;
  tabId: number;
  windowId: number;
  url: string;
  title: string;
  canReopen: boolean;
  documentToken?: string;
  mode: Mode;
  retain: boolean;
  autoOpen: boolean;
  opened?: boolean;
  connection?: string;
}

export interface Settings {
  backend: string;
  token: string;
  theme: 'light' | 'dark' | 'system';
  autoOpen: boolean;
  ai: boolean;
  screenshot: boolean;
  retain: boolean;
}

export const defaultSettings: Settings = {
  backend: 'http://127.0.0.1:8765', token: '', theme: 'system', autoOpen: true,
  ai: true, screenshot: false, retain: true,
};

export type Rect = [number, number, number, number];
export interface DomNode {
  ref: number;
  parent: number | null;
  tag: string;
  selector: string;
  attrs: Record<string, string>;
  text: string;
  visible: boolean;
  tab_index: number;
  rect: Rect | null;
  contrast?: { color: string; background: string; size: number; weight: number };
}
export type Rule = 'button-name' | 'aria-valid-attr' | 'aria-valid-attr-value' | 'duplicate-id-aria';
export type Limitation = 'frames' | 'shadow' | 'truncated' | 'screenshot' | 'browser_checks' | 'changed';
export interface Collection {
  documentToken: string;
  url: string;
  title: string;
  canReopen: boolean;
  nodes: DomNode[];
  checks: { rule: Rule; ref: number; attribute?: string }[];
  limitations: Limitation[];
  viewport: [number, number];
  masks: Rect[];
  captureAllowed: boolean;
}
export type Snapshot = Pick<Collection, 'url' | 'title' | 'nodes' | 'checks' | 'limitations' | 'viewport'> & {
  id: string; mode: Mode; retain: boolean; collection_ms: number; screenshot?: string;
};

export interface Evidence {
  ref: number; selector: string; tag: string; text: string;
  attributes: Record<string, string>; rect: Rect | null; details: Record<string, unknown>;
}
export interface Finding {
  confirmed: boolean; severity: 'high' | 'moderate' | 'review'; origin: 'automatic' | 'browser' | 'visual' | 'semantic';
  message: string; recommendation: string | null; example: string | null; evidence: Evidence;
}
export interface Criterion {
  id: string; title: string; themeId: string; impact: string; method: keyof typeof methods;
  evaluationMethod: keyof typeof methods;
  officialReference: string; status: CriterionStatus | null; evaluated: boolean;
  particularCases: string[]; technicalNotes: string[];
  tests: { id: string; conditions: string[]; status: CriterionStatus | null; summary: string; testedElements: number }[];
  findings: Finding[]; recommendations: string[];
}
export interface Report {
  id: string; title: string; url: string; mode: Mode; version: string; startedAt: number; finishedAt: number;
  screenshot: string | null; themes: { id: string; title: string }[]; criteria: Criterion[];
  limitations: string[]; summary: Summary; totalCriteria: number; evaluatedCriteria: number; issues: number;
  outOfScopeCriteria?: number;
  executedTests: number; totalTests: number;
}
