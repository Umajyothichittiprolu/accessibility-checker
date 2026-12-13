import { Box, Issue } from '../../core/models';
import { markerPosition, numberFindings, placeInWords } from './findings';
import { groupMarkers } from './marker-groups';

const screenshot = { url: '/api/scans/1/screenshot', width: 1000, height: 4000 };

const box = (x: number, y: number, width = 100, height = 40): Box => ({ x, y, width, height });

const issue = (...boxes: (Box | null)[]) => ({ elements: boxes.map((b) => ({ box: b })) }) as Issue;

describe('numberFindings', () => {
  it('counts on from one issue to the next', () => {
    const numbered = numberFindings([issue(null, null), issue(null)], screenshot);
    expect(numbered.map(({ findings }) => findings.map((f) => f.number))).toEqual([[1, 2], [3]]);
  });
});

describe('markerPosition', () => {
  it('turns pixels into percent', () => {
    expect(markerPosition(box(100, 400), screenshot)).toEqual({
      left: 10,
      top: 10,
      width: 10,
      height: 1,
    });
  });

  it('cuts off what sticks out of the screenshot', () => {
    expect(markerPosition(box(-50, 3980), screenshot)).toEqual({
      left: 0,
      top: 99.5,
      width: 5,
      height: 0.5,
    });
  });

  it.each([
    ['has no position', null],
    ['lies below the captured part', box(0, 4000)],
    ['lies left of the page', box(-500, 10)],
    ['lies right of the page', box(1000, 10)],
  ])('gives no marker when the element %s', (_, position) => {
    expect(markerPosition(position, screenshot)).toBeNull();
  });
});

describe('placeInWords', () => {
  it('tells the place, or why there is none', () => {
    expect(placeInWords(box(850, 1000), screenshot)).toBe('25% down the screenshot, on the right.');
    expect(placeInWords(box(0, 5000), screenshot)).toContain('Not marked');
    expect(placeInWords(null, screenshot)).toContain('Not marked');
    expect(placeInWords(box(0, 0), null)).toContain('no screenshot');
  });
});

describe('groupMarkers', () => {
  const size = { width: 500, height: 2000 };
  const gap = { x: 40, y: 30 };
  const numbers = (...boxes: (Box | null)[]) => {
    const [{ findings }] = numberFindings([issue(...boxes)], screenshot);
    return groupMarkers(findings, size, gap).map((g) => g.findings.map((f) => f.number));
  };

  it('joins markers that would overlap and leaves others alone', () => {
    // Drawn at half size, 60 px on the page are 30 px on the screen.
    expect(numbers(box(0, 0), box(60, 0), box(0, 59), box(0, 60), box(80, 0))).toEqual([
      [1, 2, 3],
      [4],
      [5],
    ]);
  });

  it('leaves out elements without a marker', () => {
    expect(numbers(null, box(0, 0), box(0, 9000))).toEqual([[2]]);
  });
});
