import { LearnLink } from './LearnLink.tsx';
import { Notice } from './Notice.tsx';

/**
 * The one line a panel shows where Claude would act when no key is set (UX3, V-16): what is off,
 * and a link to the guide's Keys section, instead of the setup text repeated in every panel.
 */
export function ClaudeOff({
  to,
}: {
  /** What Claude would do here: "translate a strategy". */ to: string;
}) {
  return (
    <Notice>
      Claude is off, so it cannot {to}.{' '}
      <LearnLink target="guide-getting-started#keys">How to turn it on</LearnLink>
    </Notice>
  );
}
