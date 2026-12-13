import { parseIndicatorList } from '../api/indicators.ts';
import { appDrawingDefault, lookOf, newDrawing } from '../drawings/manager.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { sanitizeMyDefaults, useMyDefaults } from '../store/myDefaultsStore.ts';
import { INDICATORS, MA_CROSS_SPEC } from '../test/render.tsx';
import { addIndicator } from './indicatorActions.ts';
import { dashedStyle } from './useChartIndicators.ts';
import { checked, differences, isSet, mineFor } from './myIndicatorDefaults.ts';

const [, ema] = parseIndicatorList(INDICATORS);
const [cross] = parseIndicatorList([MA_CROSS_SPEC]);

function specs() {
  if (ema === undefined || cross === undefined) throw new Error('fixture');
  return { ema, cross, line: ema.outputs[0]?.name ?? '' };
}

beforeEach(() => {
  useIndicatorStore.setState({ instances: [], seq: 0 });
  useMyDefaults.setState(useMyDefaults.getInitialState());
});

describe('my indicator defaults (DEF10)', () => {
  it('keeps only what differs from the registry', () => {
    const { ema, line } = specs();
    const out = ema.outputs[0];
    if (out === undefined) throw new Error('fixture');
    const same = { [line]: { color: out.color.toUpperCase(), lineWidth: out.lineWidth } };
    expect(differences(ema, { length: 9, source: 'close' }, same)).toEqual({
      params: {},
      styles: {},
    });
    const mine = differences(
      ema,
      { length: 20, source: 'close' },
      {
        [line]: { color: out.color, lineWidth: out.lineWidth, lineStyle: 'dashed', visible: false },
      },
    );
    expect(mine).toEqual({
      params: { length: 20 },
      styles: {
        [line]: { color: out.color, lineWidth: out.lineWidth, lineStyle: 'dashed', visible: false },
      },
    });
    expect(isSet(mine)).toBe(true);
    expect(isSet({ params: {}, styles: {} })).toBe(false);
  });

  it('drops quietly what the registry no longer takes', () => {
    const { ema, line } = specs();
    expect(
      checked(ema, {
        params: { length: 0, gone: 3, source: 'close' },
        styles: {
          [line]: { color: '#ff0000', lineWidth: 2 },
          old: { color: '#000000', lineWidth: 1 },
        },
      }),
    ).toEqual({
      params: { source: 'close' },
      styles: { [line]: { color: '#ff0000', lineWidth: 2 } },
    });
  });

  it('a new indicator opens with my default; explicit params win; one on the chart keeps its own', () => {
    const { ema, line } = specs();
    addIndicator(ema);
    useMyDefaults.getState().saveIndicator('ema', {
      params: { length: 21 },
      styles: { [line]: { color: '#ff0000', lineWidth: 3 } },
    });
    expect(mineFor(ema).params).toEqual({ length: 21 });
    addIndicator(ema);
    addIndicator(ema, { length: 50 });
    const [first, second, third] = useIndicatorStore.getState().instances;
    expect(first?.params['length']).toBe(9);
    expect(first?.styles[line]).toBeUndefined();
    expect(second?.params).toMatchObject({ length: 21, source: 'close' });
    expect(second?.styles[line]).toEqual({ color: '#ff0000', lineWidth: 3 });
    expect(third?.params['length']).toBe(50);

    useMyDefaults.getState().saveIndicator('ema', null);
    expect(useIndicatorStore.getState().instances[1]?.params['length']).toBe(21);
  });
});

describe('my default interval (LP8)', () => {
  it('is saved, opens a new indicator on it, and is dropped for one that takes none', () => {
    const { ema } = specs();
    const mine = differences(ema, { length: 9, source: 'close' }, {}, '1D');
    expect(mine).toEqual({ params: {}, styles: {}, interval: '1D' });
    expect(isSet(mine)).toBe(true);
    useMyDefaults.getState().saveIndicator('ema', mine);
    addIndicator(ema);
    expect(useIndicatorStore.getState().instances[0]?.interval).toBe('1D');
    expect(checked({ ...ema, higherInterval: false }, mine)).toEqual({ params: {}, styles: {} });
    const blocked = { ...ema, higherInterval: false };
    expect(differences(blocked, { length: 9, source: 'close' }, {}, '1D')).toEqual({
      params: {},
      styles: {},
    });
    expect(sanitizeMyDefaults({ indicators: { ema: { interval: '5m' } } }).indicators).toEqual({
      ema: { params: {}, styles: {} },
    });
  });
});

describe('my drawing defaults (DEF10)', () => {
  it('a new drawing takes its tool’s my default, else the app’s', () => {
    expect(appDrawingDefault('rectangle')).toEqual({
      line_color: '#2962FF',
      line_width: 1,
      line_style: 'solid',
      fill: true,
    });
    expect(appDrawingDefault('text').font_size).toBe(14);
    useMyDefaults.getState().saveDrawing('rectangle', {
      line_color: '#123456',
      line_width: 3,
      line_style: 'dotted',
      fill: false,
    });
    const box = newDrawing('rectangle', [], 'a');
    expect(box.style).toEqual({ line_color: '#123456', line_width: 3, line_style: 'dotted' });
    expect(box.props.fill).toBe(false);
    expect(lookOf(box)).toEqual(useMyDefaults.getState().drawings.rectangle);
    const line = newDrawing('trend_line', [], 'b');
    expect(line.style).toEqual({ line_color: '#2962FF', line_width: 2, line_style: 'solid' });
    useMyDefaults.getState().saveDrawing('text', {
      line_color: '#ff0000',
      line_width: 2,
      line_style: 'solid',
      font_size: 24,
    });
    expect(newDrawing('text', [], 'c').props).toMatchObject({ text: 'Text', font_size: 24 });
    // Another tool's field is never put on a drawing (its save would be refused).
    useMyDefaults.setState({
      drawings: {
        trend_line: {
          line_color: '#ff0000',
          line_width: 2,
          line_style: 'solid',
          fill: true,
          font_size: 20,
        },
      },
    });
    expect(newDrawing('trend_line', [], 'e').props).toEqual({});
    expect(sanitizeMyDefaults({ drawings: useMyDefaults.getState().drawings }).drawings).toEqual({
      trend_line: { line_color: '#ff0000', line_width: 2, line_style: 'solid' },
    });
    // The icon picked in the toolbar still goes on top.
    expect(newDrawing('icon', [], 'd', { icon: 'flag' }).props.icon).toBe('flag');
  });
});

describe('a dashed line’s style (DEF10)', () => {
  it('is the same object while neither the style nor the dash changes', () => {
    const style = { shape: 'line' };
    expect(dashedStyle(style, undefined)).toBe(style);
    const dashed = dashedStyle(style, 'dashed');
    expect(dashed).toEqual({ shape: 'line', line_style: 'dashed' });
    expect(dashedStyle(style, 'dashed')).toBe(dashed);
    expect(dashedStyle(style, 'dotted')).not.toBe(dashed);
  });
});
