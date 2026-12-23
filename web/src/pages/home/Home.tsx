import "@fontsource-variable/newsreader/opsz.css";
import "@fontsource-variable/newsreader/opsz-italic.css";
import "@fontsource/caveat/700.css";
import "@fontsource/public-sans/700.css";
import "@fontsource/jetbrains-mono/500.css";
import "../site/chrome.css";
import "./home.css";
import "./book.css";
import { useEffect, useRef } from "react";
import { HOME } from "../../messages";
import { Footer } from "../site/Footer";
import { isSignedIn } from "../site/session";
import { TopBar } from "../site/TopBar";
import { useHashScroll } from "../site/useHashScroll";
import { Book } from "./Book";
import { Closing } from "./Closing";
import { mountHome } from "./engine/mount";
import { useBrowserLayoutEffect } from "./useBrowserLayoutEffect";
import { RealApp } from "./RealApp";

// The public front door (multi mode's "/"): a book whose spreads turn as you scroll, then the real app. The markup
// is static (pre-rendered for readers without a script); engine/ moves it. Loaded as its own chunk, so a visitor
// never downloads the reading app or its graph library.
export default function Home({ signedIn = isSignedIn() }: { signedIn?: boolean }) {
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => { document.title = HOME.title; }, []);
  useBrowserLayoutEffect(() => mountHome(root.current!), []);
  useHashScroll();
  return (
    <div className="lp hp" ref={root}>
      <main>
        <div className="hp-scene" data-hp="scene">
          <div className="hp-stick" data-hp="stick">
            <canvas className="hp-sky" data-hp="sky" aria-hidden="true" />
            <TopBar signedIn={signedIn} />
            <Book signedIn={signedIn} />
          </div>
        </div>
        <RealApp />
        <Closing signedIn={signedIn} />
      </main>
      <Footer />
      <p className="hp-sr" aria-live="polite" data-hp="live" />
    </div>
  );
}
