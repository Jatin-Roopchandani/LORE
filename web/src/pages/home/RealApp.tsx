import { useState } from "react";
import { HOME } from "../../messages";
import { Text } from "./marks";

const R = HOME.real;

// The screenshots (web/public/home), with their sizes; `phone` is the taller crop a narrow screen gets.
const SHOTS = [
  { key: "line", copy: R.line, src: "/home/ask-line.webp", size: [1440, 842], phone: { src: "/home/ask-line-phone.webp", size: [780, 1440] } },
  { key: "graph", copy: R.graph, src: "/home/profile.webp", size: [2092, 1224], phone: { src: "/home/profile-phone.webp", size: [780, 1190] } },
  { key: "limit", copy: R.limit, src: "/home/limit.webp", size: [704, 848], phone: null },
];

// "Here's the real app": on a wide screen the three share one frame and their titles are the tabs; on a phone all
// three show in turn.
export function RealApp() {
  const [picked, setPicked] = useState("line");
  return (
    <div className="hp-plain" id="real" data-hp="real" tabIndex={-1}>
      <div className="hp-real">
        <h2 className="hp-realh">{R.title}</h2>
        {SHOTS.map(({ key, copy, src, size, phone }) => (
          <section key={key} className={`hp-feat is-${key}${picked === key ? " is-on" : ""}`}>
            <div className="hp-say" onClick={() => setPicked(key)}>
              <h2><button type="button" className="hp-pick" aria-pressed={picked === key}>{copy.title}</button></h2>
              <p><Text parts={copy.body} /></p>
            </div>
            <figure className="hp-sheet">
              <picture>
                {phone && <source media="(max-width:900px)" srcSet={phone.src} width={phone.size[0]} height={phone.size[1]} />}
                <img src={src} width={size[0]} height={size[1]} loading="lazy" decoding="async" alt={copy.alt} />
              </picture>
              <figcaption className="hp-hn"><Text parts={copy.note} /></figcaption>
            </figure>
          </section>
        ))}
      </div>
    </div>
  );
}
