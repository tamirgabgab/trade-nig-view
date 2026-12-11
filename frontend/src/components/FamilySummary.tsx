import { LearnLink } from './LearnLink.tsx';
import { BENCHMARKS, METHODS, type FamilyTests } from './familyText.ts';
import { format } from './formatNumber.ts';

/**
 * A family's tests in one paragraph (QB3, ADR 0147): how many distinct members survive it
 * (Romano-Wolf StepM), how many are discoveries at the false discovery rate (Benjamini-Hochberg
 * or -Yekutieli), and Hansen's SPA p-values for the best of them, consistent with the lower and
 * upper (White's Reality Check) beside it. `against` names the benchmark when it is not generic.
 */
export function FamilySummary({
  f,
  against,
  className,
}: {
  f: FamilyTests;
  against?: string;
  className?: string | undefined;
}) {
  const p = f.params;
  const name = against ?? BENCHMARKS[f.benchmark];
  return (
    <p className={className} data-digits aria-label={`Tests on the family against ${name}`}>
      Tests on the family against {name}: {format(f.survivors, 'count')} of{' '}
      {format(f.tested, 'count')} distinct candidates survive it (Romano-Wolf StepM at{' '}
      {format(p.alpha, 'fraction')}); {format(f.discoveries, 'count')} are discoveries at a false
      discovery rate of {format(p.q, 'fraction')} ({METHODS[p.method]}). Hansen&apos;s SPA p-value
      that the best is no better than {name}: {format(f.spa_consistent, 'stat')} (lower{' '}
      {format(f.spa_lower, 'stat')}, White&apos;s Reality Check {format(f.spa_upper, 'stat')});{' '}
      {format(p.draws, 'count')} stationary-bootstrap draws in blocks of{' '}
      {format(f.block_bars, 'count')} bars over {format(f.bars, 'count')}. A survivor is a candidate
      to study, not a proven edge; t above 3 (Harvey, Liu and Zhu) is a note, not a test.{' '}
      <LearnLink target="multiple-testing">How it works</LearnLink>
    </p>
  );
}
