import { useEffect, useState, type RefObject } from 'react';

/** How far outside the scrolled box still counts: a card is read before it is scrolled to. */
const AHEAD = '300px 0px';

/** Whether the element is on the screen or near it, in the box marked `data-wall-scroll`. */
export function useNear(ref: RefObject<HTMLElement | null>): boolean {
  const [near, setNear] = useState(false);
  useEffect(() => {
    const element = ref.current;
    if (element === null) return;
    const observer = new IntersectionObserver(
      (entries) => {
        setNear(entries.at(-1)?.isIntersecting === true);
      },
      // The margin counts from the box that scrolls, not from the window it is cut by.
      { root: element.closest('[data-wall-scroll]'), rootMargin: AHEAD },
    );
    observer.observe(element);
    return () => {
      observer.disconnect();
    };
  }, [ref]);
  return near;
}
