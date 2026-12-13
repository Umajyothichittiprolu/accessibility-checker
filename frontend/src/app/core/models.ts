// The shapes the API sends. Dates are ISO 8601 text in UTC.

export type ScanStatus = 'queued' | 'running' | 'done' | 'failed';
export type Severity = 'critical' | 'serious' | 'moderate';

export interface ScanSummary {
  id: string;
  url: string;
  finalUrl: string | null;
  pageTitle: string | null;
  host: string;
  status: ScanStatus;
  error: string | null;
  createdAt: string;
  finishedAt: string | null;
  score: number | null;
  /** Number of affected elements per severity. */
  counts: Record<Severity, number>;
}

export interface Scan extends ScanSummary {
  issues: Issue[];
  needsReview: Issue[];
  passedRules: PassedRule[];
  screenshot: Screenshot | null;
  previous: PreviousScan | null;
}

export interface PassedRule {
  ruleId: string;
  title: string;
}

export interface Screenshot {
  url: string;
  width: number;
  height: number;
}

export interface PreviousScan {
  id: string;
  score: number;
  createdAt: string;
  newCount: number;
  fixedCount: number;
}

export interface WcagCriterion {
  criterion: string;
  name: string;
  level: string;
  url: string;
}

/** One check with its explanation. */
export interface Rule {
  ruleId: string;
  title: string;
  severity: Severity;
  wcag: WcagCriterion[];
  bestPractice: boolean;
  description: string;
  whoIsAffected: string;
  howToFix: string;
  exampleBefore: string;
  exampleAfter: string;
}

/** A rule that found something, with the elements it found. */
export interface Issue extends Rule {
  /** All affected elements. `elements` holds at most the first 50. */
  total: number;
  elements: AffectedElement[];
}

export interface AffectedElement {
  selector: string;
  html: string;
  message: string;
  box: Box | null;
  contrast: ElementContrast | null;
}

/** Position on the screenshot, in screenshot pixels. */
export interface Box {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface ElementContrast {
  foreground: string;
  background: string;
  ratio: number;
  required: number;
  suggestedForeground: string | null;
}

export interface ScanPage {
  items: ScanSummary[];
  total: number;
  page: number;
  pageSize: number;
}

export interface TrendPoint {
  id: string;
  createdAt: string;
  score: number;
}

export interface ContrastResult {
  ratio: number;
  passes: {
    aaNormal: boolean;
    aaLarge: boolean;
    aaaNormal: boolean;
    aaaLarge: boolean;
  };
  suggestedForeground: string | null;
}
