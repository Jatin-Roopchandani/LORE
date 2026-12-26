import { KeyboardEvent, useEffect, useRef, useState } from "react";
import { HOME } from "../../../messages";
import { placeAsk } from "../engine/askPlacement";
import { NARROW, REDUCED_MOTION } from "../engine/media";
import { useBrowserLayoutEffect } from "../useBrowserLayoutEffect";
import { Coffee, Note, Page, Text } from "../marks";

const A = HOME.anyLine, L = HOME.line;
const matches = (query: string) => typeof window.matchMedia === "function" && window.matchMedia(query).matches;

// The chosen question shows at once; its answer follows after a beat. A phone has the card under the line's page,
// a wide screen on the facing page (CSS picks which).
function Answer({ asked, answered, where }: { asked: number; answered: number; where: "home" | "line" }) {
  const a = L.answers[answered];
  return (
    <div className={`hp-answer hp-panel is-${where}${asked !== answered ? " is-wait" : ""}`} aria-live="polite">
      <div className="hp-q">{L.answers[asked].q}</div>
      <div className="hp-ans">{a.a} <span className="hp-cite">{A.cite}</span></div>
      <div className="hp-src">{a.src}</div>
    </div>
  );
}

// Spread two: ask about any line of a real first chapter.
export function AskAnyLine() {
  const [asked, setAsked] = useState(2);
  const [answered, setAnswered] = useState(2);
  const timer = useRef<number>();
  const prose = useRef<HTMLDivElement>(null);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  useBrowserLayoutEffect(() => {
    const book = prose.current?.closest('[data-hp="book"]');
    if (book) placeAsk(book, matches(NARROW));
  }, [asked]);
  const answer = (i: number) => { window.clearTimeout(timer.current); setAnswered(i); };
  const pick = (i: number) => {
    window.clearTimeout(timer.current);
    setAsked(i);
    timer.current = window.setTimeout(() => setAnswered(i), matches(REDUCED_MOTION) ? 0 : 550);
  };
  const keys = (e: KeyboardEvent, i: number) => {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(i); }
  };
  return (
    <>
      <Page head={[A.running, A.tag]}>
        <h2>{A.title}</h2>
        <p>{A.body}</p>
        <div className="hp-fill is-mid">
          <Answer asked={asked} answered={answered} where="home" />
          <div className="hp-chips">{A.chips.map((c) => <span key={c}>{c}</span>)}</div>
        </div>
        <p className="hp-quiet">{A.reader}</p>
        <Note className="is-ph hp-t62" lines={[[A.struck], ...A.note]} />
        <Coffee className="is-low" spill />
      </Page>
      <Page head={[L.book, L.chapter]} className="hp-askpage">
        <div className="hp-prose" ref={prose}>
          {L.prose.map((paragraph, p) => (
            <p key={p}>
              {paragraph.map((part, i) => typeof part === "object" && "q" in part
                ? (
                  <span key={i} className="hp-ask" data-hp="ask" role="button" tabIndex={0} aria-pressed={asked === part.q}
                    onClick={() => pick(part.q)} onKeyDown={(e) => keys(e, part.q)}><Text parts={part.text} /></span>
                )
                : <Text key={i} parts={[part]} />)}
            </p>
          ))}
        </div>
        <button type="button" className="hp-askpop" onClick={() => answer(asked)}>{L.ask}</button>
        <Answer asked={asked} answered={answered} where="line" />
        <Note className="is-ph is-asknote" hp="ask-note" lines={L.note} />
      </Page>
    </>
  );
}
