import type { Calc } from '../store/calcSettings.ts';
import { calcText } from './calcText.ts';
import f from './ForecastPanel.module.css';

/** A result's line naming the calculation values it used, when they are not the defaults. */
export function CalcNote({ calc }: { calc: Calc | undefined }) {
  const text = calcText(calc);
  return text === null ? null : <p className={f.note}>{text}</p>;
}
