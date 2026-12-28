import { HOME } from "../../messages";
import { AskAnyLine } from "./spreads/AskAnyLine";
import { NoSpoilers } from "./spreads/NoSpoilers";
import { Story } from "./spreads/Story";
import { WorldsLibrary } from "./spreads/WorldsLibrary";
import { YourAi } from "./spreads/YourAi";

const B = HOME.book;

// The desk: the book with its five spreads, the page buttons, and the hint to scroll.
export function Book({ signedIn }: { signedIn: boolean }) {
  return (
    <div className="hp-desk" data-hp="desk">
      <div className="hp-frame" data-hp="frame">
        <div className="hp-book" data-hp="book" role="group" aria-label={B.label}>
          <div className="hp-boards" />
          <div className="hp-clipper">
            <Story signedIn={signedIn} />
            <AskAnyLine />
            <NoSpoilers />
            <WorldsLibrary />
            <YourAi signedIn={signedIn} />
            <div className="hp-corner" data-hp="corner" />
          </div>
        </div>
      </div>
      <div className="hp-ctl" data-hp="controls" role="group" aria-label={B.pagesLabel}>
        <button type="button" data-hp="previous" aria-label={B.previous} disabled>←</button>
        <div className="hp-tabs">
          {B.spreads.map((name, i) => <button key={name} type="button" data-hp="tab" data-spread={i} aria-current={i === 0}>{name}</button>)}
        </div>
        <button type="button" data-hp="next" aria-label={B.next}>→</button>
        <a className="hp-skip" href="#real">{B.skip}</a>
      </div>
      <div className="hp-cue" data-hp="cue" aria-hidden="true">
        <svg viewBox="0 0 16 24">
          <rect x="1" y="1" width="14" height="22" rx="7" fill="none" stroke="currentColor" strokeWidth="1.6" />
          <circle cx="8" cy="7" r="1.8" fill="currentColor" />
        </svg>
        {B.cue}
      </div>
    </div>
  );
}
