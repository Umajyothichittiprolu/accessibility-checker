import { Finding } from './findings';

/** One marker on the screenshot. It stands for several findings when they are very close. */
export interface MarkerGroup {
  findings: Finding[];
  left: number;
  top: number;
}

/**
 * Puts markers that would cover each other into one group.
 *
 * Each finding joins the first group that is too close, or else starts a new
 * one. So two groups are never closer than `minGap`, and every marker keeps
 * enough room to be pressed.
 *
 * @param size how large the screenshot is drawn right now, in CSS pixels
 * @param minGap the smallest allowed distance between two markers, in CSS pixels
 */
export function groupMarkers(
  findings: Finding[],
  size: { width: number; height: number },
  minGap: { x: number; y: number },
): MarkerGroup[] {
  const groups: MarkerGroup[] = [];
  for (const finding of findings) {
    if (!finding.marker) {
      continue;
    }
    const { left, top } = finding.marker;
    const near = groups.find(
      (group) =>
        (Math.abs(group.left - left) / 100) * size.width < minGap.x &&
        (Math.abs(group.top - top) / 100) * size.height < minGap.y,
    );
    if (near) {
      near.findings.push(finding);
    } else {
      groups.push({ findings: [finding], left, top });
    }
  }
  return groups;
}
