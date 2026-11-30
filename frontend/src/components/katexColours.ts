/** The part of a HAST node this plugin reads (`hast` is only a transitive dependency). */
interface Node {
  properties?: Record<string, unknown>;
  children?: Node[];
}

/**
 * Rehype plugin, after rehype-katex: a `\textcolor` symbol takes the colour of its line on the
 * chart, which as text can miss 4.5:1 (V6-1). The colour is mixed with the theme's text colour;
 * 45% is the most that keeps every learn-page colour at 4.5:1 in every theme.
 */
export function readableKatexColours() {
  return (tree: Node): void => {
    const walk = (node: Node): void => {
      const style = node.properties?.['style'];
      if (node.properties && typeof style === 'string')
        node.properties['style'] = style.replace(
          /(^|;)\s*color:\s*([^;]+)/g,
          '$1color:color-mix(in srgb, $2 45%, var(--color-text))',
        );
      node.children?.forEach(walk);
    };
    walk(tree);
  };
}
