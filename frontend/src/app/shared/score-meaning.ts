/** The score in words. 100 only means that our automatic checks found nothing. */
export function scoreMeaning(score: number): string {
  if (score === 100) return 'The automatic checks found no problems';
  if (score >= 90) return 'A few problems to fix';
  if (score >= 70) return 'Some problems to fix';
  if (score >= 50) return 'Many problems to fix';
  return 'Serious barriers for many people';
}
