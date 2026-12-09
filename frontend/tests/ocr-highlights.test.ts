import assert from 'node:assert/strict';
import { test } from 'node:test';
import { ocrHighlights, type OcrWord } from '../src/ocr-highlights.ts';

// One OCR line of words, 0.1 apart, as saved at import.
function line(text: string): OcrWord[] {
  return text.split(' ').map((word, index) => [word, index / 10, 0.2, 0.05, 0.02]);
}
const lefts = (words: OcrWord[], anchors: Parameters<typeof ocrHighlights>[1]) =>
  ocrHighlights(words, anchors).map(box => Math.round(box.left));

test('places a saved quote on its OCR words, ignoring case and punctuation', () => {
  assert.deepEqual(lefts(line('Keep it simple, said the Author.'), [{ quote: 'it simple said' }]), [10, 20, 30]);
});

test('places a repeated quote by the words around it', () => {
  const words = line('the cat sat and the cat ran');
  assert.deepEqual(lefts(words, [{ quote: 'the cat', prefix: 'sat and ', suffix: ' ran' }]), [40, 50]);
  assert.deepEqual(lefts(words, [{ quote: 'the cat', prefix: '', suffix: ' sat' }]), [0, 10]);
});

test('leaves out a repeated quote its context does not decide', () => {
  const words = line('the cat sat and the cat sat');
  assert.deepEqual(lefts(words, [{ quote: 'the cat', prefix: 'and', suffix: 'sat' }]), [40, 50]);
  assert.deepEqual(lefts(words, [{ quote: 'the cat sat' }]), []);
  assert.deepEqual(lefts(words, [{ quote: 'the cat', prefix: 'dog', suffix: 'dog' }]), []);
});

test('needs the whole quote, so a partly matching quote is not shown', () => {
  assert.deepEqual(lefts(line('alpha beta gamma'), [{ quote: 'alpha beta delta' }]), []);
});

test('places nothing on a page without saved words', () => {
  assert.deepEqual(ocrHighlights([], [{ quote: 'anything' }]), []);
});
