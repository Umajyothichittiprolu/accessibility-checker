import { trendDots } from './trend-dots';

describe('trendDots', () => {
  const point = (score: number) => ({ id: String(score), createdAt: '', score });

  it('spreads the checks over the full width, with high scores at the top', () => {
    const dots = trendDots([point(0), point(40), point(100)]);
    expect(dots.map(({ x, y }) => [x, y])).toEqual([
      [0, 100],
      [50, 60],
      [100, 0],
    ]);
  });

  it('copes with one check and with none', () => {
    expect(trendDots([point(80)])).toMatchObject([{ x: 0, y: 20 }]);
    expect(trendDots([])).toEqual([]);
  });
});
