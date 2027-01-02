import { describe, expect, it } from 'vitest';

import type { Find } from '../src/api';
import { details, labelled, linesOf, pieces } from '../src/text';

const find = (start: number, end: number, label: string): Find => ({ kind: 'PERSON', start, end, label });

describe('pieces', () => {
  it('counts an emoji as one character, like Python does', () => {
    expect(pieces('😀👩‍🔧 Sana ہے', [find(5, 9, '[PERSON_1]')])).toEqual([
      { text: '😀👩‍🔧 ' },
      { text: 'Sana', find: find(5, 9, '[PERSON_1]') },
      { text: ' ہے' },
    ]);
  });

  it('handles details at both ends, side by side, and none', () => {
    const both = [find(0, 2, '[A_1]'), find(2, 4, '[A_2]')];
    expect(pieces('aabb', both).map((piece) => piece.text)).toEqual(['aa', 'bb']);
    expect(pieces('abc', [])).toEqual([{ text: 'abc' }]);
    expect(pieces('', [])).toEqual([]);
  });
});

it('lists a detail once, however often it is in the text', () => {
  expect(details('aXaXb', [find(1, 2, '[A_1]'), find(3, 4, '[A_1]')]).map((one) => one.value)).toEqual(['X']);
});

it('only draws labels that were handed out', () => {
  expect(labelled('[A_1] and [B_9][A_1]', [find(0, 1, '[A_1]')])).toEqual([
    { text: '[A_1]', label: true },
    { text: ' and ', label: false },
    { text: '[B_9]', label: false },
    { text: '[A_1]', label: true },
  ]);
});

it('cuts at every kind of line end, also inside a detail, and keeps empty lines', () => {
  const plain = (text: string) => ({ text, special: false });
  expect(linesOf([plain('a\n\nb '), { text: 'X\r\nY', special: true }, plain('\n')])).toEqual([
    [plain('a')],
    [],
    [plain('b '), { text: 'X', special: true }],
    [{ text: 'Y', special: true }],
    [],
  ]);
});
