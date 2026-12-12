import { SizeCheckView } from './SizeCheckView.tsx';
import { useSizeCheck } from './useSizeCheck.ts';

/** The Trade plan's Check tab: the view on its own size request (the Desk passes its own,
 *  so each of its steps shows the answer its states are read from). */
export function SizeCheckPanel() {
  return <SizeCheckView size={useSizeCheck()} />;
}
