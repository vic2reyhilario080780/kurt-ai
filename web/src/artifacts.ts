/**
 * Lightweight artifact extraction: pulls fenced code blocks out of an
 * assistant message so they render as an openable card instead of a wall of
 * code inline in the chat bubble — same definition of "artifact" as the CLI's
 * kurt/core/artifacts.py (```lang\ncode\n```), just extracted client-side
 * since the hosted hub has no per-account filesystem to save them to.
 *
 * No cross-message versioning: each fenced block is its own artifact. The
 * gateway model has no explicit "this is an update to artifact X" signal to
 * key off, so grouping by inferred filename would be guesswork.
 */

export interface Artifact {
  id: string;
  language: string;
  title: string;
  code: string;
}

export type MessageSegment = { type: 'text'; value: string } | { type: 'artifact'; artifact: Artifact };

const FENCE = /```(\w+)?\n([\s\S]*?)```/g;

// Below this, a code block reads fine inline — promoting it to a full
// artifact card would be more friction than it saves.
const MIN_ARTIFACT_LINES = 4;
const MIN_ARTIFACT_CHARS = 200;

function titleFor(language: string, code: string): string {
  const firstLine = code.split('\n', 1)[0]?.trim() ?? '';
  const commentMatch = firstLine.match(/^(?:#|\/\/|--)\s*(.+)$/);
  if (commentMatch) return commentMatch[1].slice(0, 60);
  return language ? `${language} snippet` : 'Code snippet';
}

export function parseMessageSegments(messageKey: string, content: string): MessageSegment[] {
  const segments: MessageSegment[] = [];
  let lastIndex = 0;
  let blockIndex = 0;
  for (const match of content.matchAll(FENCE)) {
    const [full, rawLanguage, code] = match;
    const index = match.index ?? 0;
    const trimmedCode = code.trim();
    const isArtifact = trimmedCode.split('\n').length >= MIN_ARTIFACT_LINES || trimmedCode.length >= MIN_ARTIFACT_CHARS;
    if (!isArtifact) continue;
    if (index > lastIndex) segments.push({ type: 'text', value: content.slice(lastIndex, index) });
    const language = (rawLanguage || 'text').toLowerCase();
    segments.push({
      type: 'artifact',
      artifact: { id: `${messageKey}-${blockIndex}`, language, title: titleFor(language, trimmedCode), code: trimmedCode },
    });
    lastIndex = index + full.length;
    blockIndex += 1;
  }
  if (lastIndex < content.length) segments.push({ type: 'text', value: content.slice(lastIndex) });
  return segments.length > 0 ? segments : [{ type: 'text', value: content }];
}
