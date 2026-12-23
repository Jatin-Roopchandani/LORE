import "@fontsource/public-sans/700.css";
import "@fontsource/jetbrains-mono/500.css";
import "./chrome.css";
import "./written.css";
import { ReactNode, useEffect } from "react";
import { Footer } from "./Footer";
import { TopBar } from "./TopBar";
import { useHashScroll } from "./useHashScroll";

// The frame of a written page (blog, FAQ, privacy, terms, the guides): top bar, its content, footer.
export function PublicPage({ title, signedIn, children }: { title: string; signedIn: boolean; children: ReactNode }) {
  useEffect(() => { document.title = title; }, [title]);
  useHashScroll();
  return (
    <div className="lp lh">
      <TopBar signedIn={signedIn} />
      <main>{children}</main>
      <Footer faq />
    </div>
  );
}
