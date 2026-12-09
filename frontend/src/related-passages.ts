// Passages shown when no answer was given, so the reader can check what
// retrieval found. They keep retrieval's ranking; only the shown text is
// shortened; links still highlight the whole passage.

export type RelatedPassage = { page: number; section: string; excerpt: string; anchors?: string[] };

export const RELATED_LIMIT = 3;
export const EXCERPT_CHARS = 280;

/** Shorten text to at most `limit` Unicode characters, including the ellipsis. */
export function shortExcerpt(text: string, limit = EXCERPT_CHARS): string {
  const clean = text.replace(/\s+/g, ' ').trim();
  const characters = Array.from(clean);
  if (characters.length <= limit) return clean;
  if (limit < 1) return '';
  const cut = characters.slice(0, limit - 1);
  const space = cut.lastIndexOf(' ');
  return `${(space > limit / 2 ? cut.slice(0, space) : cut).join('').trimEnd()}…`;
}

/** The top passages to show beside an abstention, or none when retrieval found nothing. */
export function relatedPassages<T extends RelatedPassage>(passages: readonly T[] | undefined, limit = RELATED_LIMIT): T[] {
  return (passages ?? []).filter(passage => passage.excerpt.trim()).slice(0, limit);
}

/**
 * What a history entry keeps for reopening: up to three of the original
 * ranked passages, whole, but only for an answer without claims.
 */
export function historyRelated(claims: readonly unknown[], passages: readonly RelatedPassage[] | undefined): { related?: RelatedPassage[] } {
  if (claims.length) return {};
  const related = relatedPassages(passages).map(({ page, section, excerpt, anchors }) =>
    anchors ? { page, section, excerpt, anchors } : { page, section, excerpt });
  return related.length ? { related } : {};
}
