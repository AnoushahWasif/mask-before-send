import type { Find } from './api';

export type Piece = { text: string; find?: Find };

/** The original cut up at the details. Python counts an emoji as one character, JavaScript as two. */
export function pieces(text: string, finds: readonly Find[]): Piece[] {
  const characters = Array.from(text);
  const cut = (from: number, to?: number) => characters.slice(from, to).join('');
  const found: Piece[] = [];
  let position = 0;
  for (const find of finds) {
    found.push({ text: cut(position, find.start) }, { text: cut(find.start, find.end), find });
    position = find.end;
  }
  return [...found, { text: cut(position) }].filter((piece) => piece.text);
}

/** Every label once, with the detail it stands for, in the order they appear. */
export function details(text: string, finds: readonly Find[]): { find: Find; value: string }[] {
  const seen = new Map<string, { find: Find; value: string }>();
  for (const { text: value, find } of pieces(text, finds)) {
    if (find && !seen.has(find.label)) seen.set(find.label, { find, value });
  }
  return [...seen.values()];
}

/** The hidden text cut up at its labels. */
export function labelled(text: string, finds: readonly Find[]): { text: string; label: boolean }[] {
  const labels = new Set(finds.map((find) => find.label));
  return text
    .split(/(\[[A-Z]+_\d+\])/)
    .filter(Boolean)
    .map((part) => ({ text: part, label: labels.has(part) }));
}

export type Part = { text: string; special: boolean };

export function linesOf(parts: readonly Part[]): Part[][] {
  const lines: Part[][] = [[]];
  for (const { text, special } of parts) {
    text.split(/\r\n|\r|\n/).forEach((piece, index) => {
      if (index > 0) lines.push([]);
      if (piece) lines.at(-1)!.push({ text: piece, special });
    });
  }
  return lines;
}
