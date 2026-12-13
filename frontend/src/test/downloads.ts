/** The files the page hands the browser (`downloadBlob`), with their names and text (the text
 *  without the byte-order mark, which reading a blob drops). */
export function captureDownloads() {
  const files: { name: string; blob: Blob }[] = [];
  let made: Blob | null = null;
  const KEYS = ['createObjectURL', 'revokeObjectURL'] as const;
  const before = KEYS.map((key) => Object.getOwnPropertyDescriptor(URL, key));
  // jsdom has no object URLs of its own.
  URL.createObjectURL = (blob: Blob) => {
    made = blob;
    return 'blob:test';
  };
  URL.revokeObjectURL = () => undefined;
  const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (
    this: HTMLAnchorElement,
  ) {
    if (made !== null) files.push({ name: this.download, blob: made });
  });
  return {
    names: () => files.map((file) => file.name),
    text: (index: number) => files[index]?.blob.text() ?? Promise.resolve(''),
    restore: () => {
      click.mockRestore();
      KEYS.forEach((key, i) => {
        const was = before[i];
        if (was === undefined) Reflect.deleteProperty(URL, key);
        else Object.defineProperty(URL, key, was);
      });
    },
  };
}
