import { TrendPoint } from '../../core/models';

export interface TrendDot extends TrendPoint {
  /** Position in percent of the drawing area, so the chart fits any width. */
  x: number;
  y: number;
}

/** Spreads the checks evenly from left to right. A score of 100 is at the top. */
export function trendDots(points: TrendPoint[]): TrendDot[] {
  const gaps = Math.max(points.length - 1, 1);
  return points.map((point, index) => ({
    ...point,
    x: (index / gaps) * 100,
    y: 100 - point.score,
  }));
}
