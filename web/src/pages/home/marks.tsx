// The book's inline marks: running text with its names, the reader's pen notes and strokes, a coffee ring.
import { Fragment, ReactNode } from "react";
import { HOME, Rich } from "../../messages";
import { kindOf, ON_AT_FIRST } from "./graphData";

// Pen strokes: the viewBox, then each stroke in the order it is drawn.
const STROKES = {
  arrowR: ["0 0 60 30", "M2 8C18 26 36 26 55 17", "M44 12L56 16 49 27"],
  arrowL: ["0 0 60 30", "M58 6C44 24 24 26 5 17", "M16 11L4 16 12 27"],
  under: ["0 0 100 10", "M2 6C28 2 60 9 98 3"],
  star: ["0 0 40 40", "M20 3L25 33 4 13 36 13 12 34 20 3"],
  heart: ["0 0 34 30", "M17 27C2 18 1 5 10 4c5-.5 7 4 7 6 0-3 3-7 8-6 9 2 8 15-8 23"],
};

export function Ink({ kind, delay, className = "" }: { kind: keyof typeof STROKES; delay: number; className?: string }) {
  const [viewBox, ...strokes] = STROKES[kind];
  return (
    <svg className={`hp-ink ${className}`} data-hp="ink" data-delay={delay} viewBox={viewBox} preserveAspectRatio="none" aria-hidden="true">
      {strokes.map((d) => <path key={d} pathLength={1} d={d} />)}
    </svg>
  );
}

export function Text({ parts }: { parts: Rich[] }): ReactNode {
  return parts.map((p, i) => {
    if (typeof p === "string") return <Fragment key={i}>{p}</Fragment>;
    if ("em" in p) return <em key={i}>{p.em}</em>;
    if ("b" in p) return <b key={i}>{p.b}</b>;
    if ("i" in p) return <i key={i}>{p.i}</i>;
    if ("br" in p) return <br key={i} />;
    if ("cite" in p) return <span key={i} className="hp-cite">{p.cite}</span>;
    if ("ev" in p) return <span key={i} className="hp-ev" data-hp="sentence"><Text parts={p.parts} /></span>;
    if ("nowrap" in p) return <span key={i} className="hp-nowrap"><Text parts={p.nowrap} /></span>;
    if ("under" in p) return <span key={i} className="hp-mk">{p.under}<Ink kind="under" delay={1.5} /></span>;
    const lit = ON_AT_FIRST.includes(p.name);
    return (
      <button key={i} type="button" className={`hp-name is-${kindOf(p.name)}${lit ? " is-lit" : ""}`} data-hp="name" data-name={p.name}
        aria-label={HOME.nameToggle(HOME.names[p.name].full)} aria-pressed={lit}>{p.text}</button>
    );
  });
}

// A note in the margin, written a line at a time. `children` is a stroke drawn after it.
export function Note({ lines, className = "", hp, children }: { lines: Rich[][]; className?: string; hp?: string; children?: ReactNode }) {
  return (
    <span className={`hp-note ${className}`} data-hp={hp}>
      {lines.map((line, i) => <span key={i} className="hp-w"><Text parts={line} />{" "}</span>)}
      {children}
    </span>
  );
}

export function Coffee({ className, spill = false }: { className: string; spill?: boolean }) {
  return (
    <svg className={`hp-coffee ${className}`} viewBox="0 0 128 128" aria-hidden="true">
      <path strokeWidth="6" d="M64 10C96 8 119 34 118 64s-24 55-55 54S9 92 11 62 34 12 64 10z" />
      {spill && <path strokeWidth="2" d="M70 16c26 4 43 25 41 50M30 105C12 90 8 66 16 46" />}
    </svg>
  );
}

// One page of the book, with its running head.
export function Page({ head, className = "", children }: { head: [string, string]; className?: string; children: ReactNode }) {
  return (
    <article className={`hp-pg ${className}`} data-hp="page">
      <div className="hp-run"><span>{head[0]}</span><span>{head[1]}</span></div>
      {children}
      <i className="hp-shade" data-hp="shade" />
    </article>
  );
}
