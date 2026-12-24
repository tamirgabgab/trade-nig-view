import Markdown, { defaultUrlTransform, type Components } from 'react-markdown';
import remarkGfm from 'remark-gfm';

import { amountsIn } from '../components/formatNumber.ts';
import { LearnLink } from '../components/LearnLink.tsx';
import { LEARN_SCHEME } from '../components/learnLinks.ts';

const REMARK = [remarkGfm];

/** `learn:` links pass; every other URL goes through react-markdown's safe default. */
const urlTransform = (url: string) =>
  url.startsWith(LEARN_SCHEME) ? url : defaultUrlTransform(url);

/**
 * Only links to the guide and the learn pages open; any other link is its text and no picture
 * loads (XY9): an answer built on injected text cannot make the page fetch an address, which could
 * carry the user's notes away.
 */
const COMPONENTS: Components = {
  a: ({ href = '', children }) =>
    href.startsWith(LEARN_SCHEME) ? (
      <LearnLink target={href.slice(LEARN_SCHEME.length)}>{children}</LearnLink>
    ) : (
      <span>{children}</span>
    ),
  img: ({ alt = '' }) => <span>{alt}</span>,
};

/** An answer's text: Markdown, no raw HTML. Every amount in it is hidden while Hide amounts is on
 *  (QW5): Claude may have read the portfolio. */
export function ChatMarkdown({ text }: { text: string }) {
  return (
    <Markdown remarkPlugins={REMARK} components={COMPONENTS} urlTransform={urlTransform} skipHtml>
      {amountsIn(text)}
    </Markdown>
  );
}
