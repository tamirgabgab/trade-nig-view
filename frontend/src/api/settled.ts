/**
 * A mutation's `onSettled`: `read` asks again for what it changed. A success waits for it, so the
 * old value does not show for a moment; a failure does not: while the server does not answer the
 * reads wait for it (main.tsx), and the form would never say so (QW2).
 */
export const settled = (read: () => Promise<unknown>) => (_data: unknown, error: Error | null) => {
  const done = read();
  return error === null ? done : undefined;
};
