import { useEffect, useState } from "react";
import { formatStars } from "./stars";

// The server marks the public pages with <meta> tags (lore/web/public_pages.py): a signed-in visitor, and the
// repository's star count.
const meta = (name: string, doc: Document | undefined = typeof document === "undefined" ? undefined : document) =>
  doc?.querySelector(`meta[name="${name}"]`)?.getAttribute("content");

// So the page offers "Open LORE" from its first frame without asking /api/me (which a signed-out visitor would
// answer with a 401). Signed out when pre-rendered (web/scripts/prerender.tsx: no document).
export const isSignedIn = (doc?: Document) => meta("lore-signed-in", doc) === "1";

// Read after mounting: the pre-rendered page holds the fallback, so hydration must start from it too.
export function useStars(): string {
  const [stars, setStars] = useState(() => formatStars(null));
  useEffect(() => { setStars(formatStars(meta("lore-stars"))); }, []);
  return stars;
}
