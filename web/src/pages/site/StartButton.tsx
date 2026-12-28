import { SITE } from "../../messages";

// The one call to action: sign in to start, or straight back to the app when already signed in. `compact` lets the
// top bar drop "for free" on a phone.
export function StartButton({ signedIn, className, compact = false }: { signedIn: boolean; className: string; compact?: boolean }) {
  if (signedIn) return <a className={className} href="/app">{SITE.openLore}</a>;
  return (
    <a className={className} href="/signin">
      <span>{SITE.start}<span className={compact ? "lp-wide" : undefined}>{SITE.startMore}</span></span>
    </a>
  );
}
