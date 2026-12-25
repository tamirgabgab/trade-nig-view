/** Scroll to a section and focus its heading (its button, where it has one). */
export function goToHeading(heading: HTMLElement | null): void {
  heading?.scrollIntoView({ block: 'start' });
  const button = heading?.querySelector('button');
  if (button == null) heading?.setAttribute('tabindex', '-1');
  (button ?? heading)?.focus({ preventScroll: true });
}
