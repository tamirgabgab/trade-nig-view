/** Each element's computed style as an inline `style` (a copy outside the page keeps its look). */
function inlineStyle(source: Element, target: Element): void {
  const style = getComputedStyle(source);
  let css = '';
  for (let i = 0; i < style.length; i++) {
    const name = style.item(i);
    css += `${name}:${style.getPropertyValue(name)};`;
  }
  target.setAttribute('style', css);
}

function copyTree(source: Element, target: Element): void {
  inlineStyle(source, target);
  [...source.children].forEach((child, i) => {
    const copy = target.children[i];
    if (copy === undefined) return;
    if (child instanceof HTMLCanvasElement) {
      // An animated background's frame as it is now (a copied canvas is blank).
      const picture = document.createElement('img');
      picture.src = child.toDataURL();
      inlineStyle(child, picture);
      copy.replaceWith(picture);
    } else copyTree(child, copy);
  });
}

/**
 * The chart's background as an image, for a snapshot with it (ER5). The background is a DOM layer
 * beneath the chart's transparent canvas (ADR 0015), so the layer is copied with each element's
 * computed style inlined and each canvas as a picture, and the browser paints the copy through an
 * SVG `foreignObject` at the screen's pixel ratio, as it paints the page. Its pictures are data
 * URLs (My image, the grain's mask), so nothing is fetched and the canvas stays readable.
 */
export async function backdropImage(layer: HTMLElement): Promise<HTMLCanvasElement> {
  const { width, height } = layer.getBoundingClientRect();
  const ratio = window.devicePixelRatio || 1;
  const copy = layer.cloneNode(true) as HTMLElement;
  copyTree(layer, copy);
  // Out of the page's stacking: at the picture's top left.
  copy.style.zIndex = 'auto';
  copy.style.left = '0';
  copy.style.top = '0';
  const markup = new XMLSerializer().serializeToString(copy);
  const svg =
    `<svg xmlns="http://www.w3.org/2000/svg" width="${String(width * ratio)}" ` +
    `height="${String(height * ratio)}" viewBox="0 0 ${String(width)} ${String(height)}">` +
    `<foreignObject x="0" y="0" width="${String(width)}" height="${String(height)}">${markup}` +
    `</foreignObject></svg>`;
  const picture = new Image();
  picture.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
  await picture.decode();
  const out = document.createElement('canvas');
  out.width = Math.round(width * ratio);
  out.height = Math.round(height * ratio);
  out.getContext('2d')?.drawImage(picture, 0, 0);
  return out;
}
