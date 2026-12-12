// Reference codes: ES-XXXX-XXXX (legacy ES-XXXX), any case, dashes optional.
// Mirrors backend/app/services/refcode.py normalise_ref.
const ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
const PATTERN = new RegExp(`^ES-?([${ALPHABET}]{4})(?:-?([${ALPHABET}]{4}))?$`);

export function normaliseRef(raw: string): string | null {
  const match = raw.replace(/\s+/g, "").toUpperCase().match(PATTERN);
  if (!match) return null;
  return match[2] ? `ES-${match[1]}-${match[2]}` : `ES-${match[1]}`;
}

// For partial search: compare without dashes or case.
export const compactRef = (raw: string) => raw.replace(/[\s-]+/g, "").toUpperCase();
