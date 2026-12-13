import { Severity } from '../core/models';

/** Worst first. Lists, counts and filters all use this order. */
export const SEVERITIES: readonly Severity[] = ['critical', 'serious', 'moderate'];

export const SEVERITY_LABELS: Record<Severity, string> = {
  critical: 'Critical',
  serious: 'Serious',
  moderate: 'Moderate',
};

export const SEVERITY_MEANINGS: Record<Severity, string> = {
  critical: 'Some people cannot use this part at all.',
  serious: 'Some people can use this part only with great effort.',
  moderate: 'Some people are slowed down or confused.',
};
