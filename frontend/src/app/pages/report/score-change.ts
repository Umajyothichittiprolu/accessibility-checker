/** Compares two scores in words: "8 points better than". */
export function scoreChange(now: number, before: number): string {
  const points = Math.abs(now - before);
  if (points === 0) return 'The same score as';
  return `${points} ${points === 1 ? 'point' : 'points'} ${now > before ? 'better' : 'worse'} than`;
}
