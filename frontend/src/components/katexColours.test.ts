import { readableKatexColours } from './katexColours.ts';

it('mixes a coloured symbol with the text colour and leaves other styles alone (V6-1)', () => {
  const symbol = { properties: { style: 'color:#2962FF;' }, children: [] };
  const box = { properties: { style: 'background-color:#F23645;' } };
  readableKatexColours()({ children: [{ children: [symbol, box] }] });
  expect(symbol.properties.style).toBe('color:color-mix(in srgb, #2962FF 45%, var(--color-text));');
  expect(box.properties.style).toBe('background-color:#F23645;');
});
