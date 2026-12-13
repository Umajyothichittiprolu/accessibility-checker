/** Accepts #1a2b3c, 1a2b3c and the short #123. Gives #rrggbb, or null when it is no colour. */
export function toHexColor(text: string): string | null {
  const match = /^#?([\da-f]{3}|[\da-f]{6})$/i.exec(text.trim());
  if (!match) {
    return null;
  }
  const digits = match[1].toLowerCase();
  return '#' + (digits.length === 3 ? digits.replace(/./g, '$&$&') : digits);
}
