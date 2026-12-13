import { AffectedElement, Box, Issue, Screenshot } from '../../core/models';

/** An affected element with the number that links the list and the screenshot. */
export interface Finding {
  number: number;
  issue: Issue;
  element: AffectedElement;
  /** Where its marker goes, or null when the screenshot does not show it. */
  marker: MarkerPosition | null;
  /** The position in words, for everybody who cannot use the screenshot. */
  place: string;
}

/** In percent of the screenshot, so markers stay in place at every size. */
export interface MarkerPosition {
  left: number;
  top: number;
  width: number;
  height: number;
}

export interface NumberedIssue {
  issue: Issue;
  findings: Finding[];
}

/** Numbers all elements from 1, in the order in which the report lists them. */
export function numberFindings(issues: Issue[], screenshot: Screenshot | null): NumberedIssue[] {
  let number = 0;
  return issues.map((issue) => ({
    issue,
    findings: issue.elements.map((element) => ({
      number: ++number,
      issue,
      element,
      marker: markerPosition(element.box, screenshot),
      place: placeInWords(element.box, screenshot),
    })),
  }));
}

/** Turns screenshot pixels into percent and cuts off what sticks out. */
export function markerPosition(
  box: Box | null,
  screenshot: Screenshot | null,
): MarkerPosition | null {
  if (!box || !screenshot || !isOnScreenshot(box, screenshot)) {
    return null;
  }
  const left = Math.max(box.x, 0);
  const top = Math.max(box.y, 0);
  const right = Math.min(box.x + box.width, screenshot.width);
  const bottom = Math.min(box.y + box.height, screenshot.height);
  return {
    left: (left / screenshot.width) * 100,
    top: (top / screenshot.height) * 100,
    width: ((right - left) / screenshot.width) * 100,
    height: ((bottom - top) / screenshot.height) * 100,
  };
}

export function placeInWords(box: Box | null, screenshot: Screenshot | null): string {
  if (!screenshot) {
    return 'There is no screenshot for this report.';
  }
  if (!box) {
    return 'This has no place on the screenshot.';
  }
  if (box.y >= screenshot.height) {
    return 'This is further down the page than the screenshot shows.';
  }
  if (!isOnScreenshot(box, screenshot)) {
    return 'This lies outside the screenshot.';
  }
  const percent = Math.round((Math.max(box.y, 0) / screenshot.height) * 100);
  const center = (box.x + box.width / 2) / screenshot.width;
  const side = center < 1 / 3 ? 'on the left' : center > 2 / 3 ? 'on the right' : 'in the middle';
  return `${percent}% down the screenshot, ${side}.`;
}

function isOnScreenshot(box: Box, screenshot: Screenshot): boolean {
  return (
    box.x < screenshot.width &&
    box.y < screenshot.height &&
    box.x + box.width > 0 &&
    box.y + box.height > 0
  );
}
