import { HOME } from "../../../messages";
import { Ink, Note, Page, Text } from "../marks";

const W = HOME.worlds, L = HOME.library;

const FIRST = [[70, 70, 48], [170, 60, 38], [60, 230, 258]];  // x, y, label's y: book one's people
const SECOND = [[320, 80, 58], [340, 210, 238]];              // book two's
const BOTH = [[150, 180], [250, 180]];                        // in both books

// One graph over a series: who came from which book, and the one still sealed.
function WorldGraph() {
  const person = (x: number, y: number) => <circle key={x} cx={x} cy={y} r="11" />;
  return (
    <svg className="hp-art" viewBox="0 0 400 420" role="img" aria-label={W.artLabel}>
      <path d="M150 180L250 180M150 180L70 70M250 180L170 60M150 180L60 230M250 180L320 80M320 80L340 210" stroke="#1E5AA0" strokeOpacity=".4" strokeWidth="2" fill="none" />
      <path d="M150 180L130 340M250 180L280 340" stroke="#BFB49A" strokeWidth="2" strokeDasharray="5 7" fill="none" />
      <g fontFamily="'Public Sans',sans-serif" fontSize="14" fontWeight="600" textAnchor="middle" fill="#17212B">
        <g fill="#8E3B32">{FIRST.map(([x, y]) => person(x, y))}</g>
        <g fill="#24485E">{SECOND.map(([x, y]) => person(x, y))}</g>
        <g fill="#B97808">{BOTH.map(([x, y]) => <circle key={x} cx={x} cy={y} r="18" />)}</g>
        {W.both.map((name, i) => <text key={name} x={BOTH[i][0]} y="218">{name}</text>)}
        {W.first.map((name, i) => <text key={name} x={FIRST[i][0]} y={FIRST[i][2]}>{name}</text>)}
        {W.second.map((name, i) => <text key={name} x={SECOND[i][0]} y={SECOND[i][2]}>{name}</text>)}
        <g fill="none" stroke="#BFB49A" strokeWidth="2" strokeDasharray="4 5"><circle cx="130" cy="340" r="14" /><circle cx="280" cy="340" r="14" /></g>
        <text x="205" y="388" fontWeight="500" fill="#6F6553">{W.sealed}</text>
      </g>
    </svg>
  );
}

// Each cover's cloth colour and the line drawing on it.
const COVERS: { id: keyof typeof L.covers; cloth: string; motif: string }[] = [
  { id: "scarlet", cloth: "#8E3B32", motif: "M86 112a26 26 0 1 1-52 0 26 26 0 1 1 52 0M79 131l22 22" },
  { id: "monte", cloth: "#24485E", motif: "M14 140q11-9 23 0t23 0 23 0 23 0M34 126l26-48 18 30 8-12 14 30" },
  { id: "pride", cloth: "#56603A", motif: "M60 150V96M60 112c-18 2-26-10-26-24 16 0 26 8 26 24zm0-6c16 2 28-8 28-24-18 0-28 10-28 24z" },
  { id: "frank", cloth: "#5B3F66", motif: "M68 72L42 116h20l-10 38 32-52H64l12-30z" },
  { id: "moby", cloth: "#7A5A22", motif: "M18 116c20-34 68-30 74 4l14-16v34l-14-10c-18 24-62 22-74-12zM34 112h2M52 80c-6-10 8-12 4-4 4-8 14-4 6 6" },
  { id: "drac", cloth: "#1F5C55", motif: "M60 96c6 10 12 4 16 0 2 14 16 6 28 4-12 12-8 20-16 28-4-8-14-8-16 4-4-8-8-8-12 0-4-8-8-8-12 0-2-12-12-12-16-4-8-8-4-16-16-28 12 2 26 10 28-4 4 4 10 10 16 0z" },
];

function Shelf() {
  return (
    <div className="hp-shelf">
      {COVERS.map(({ id, cloth, motif }) => {
        const { title, author } = L.covers[id];
        return (
          <svg key={id} viewBox="0 0 120 180" preserveAspectRatio="xMidYMid meet" role="img" aria-label={L.coverLabel(title.join(" "), author)}>
            <rect width="120" height="180" rx="5" fill={cloth} />
            <rect width="7" height="180" fill="#000" opacity=".2" />
            <g fontFamily="'Newsreader Variable',Newsreader,serif" fill="#FBF6EA" textAnchor="middle" fontSize="15">
              {title.map((line, i) => <text key={line} x="63" y={28 + i * 18}>{line}</text>)}
              <text x="63" y="169" fontSize="8" fontFamily="'Public Sans',sans-serif" letterSpacing=".6">{author.toUpperCase()}</text>
            </g>
            <path d={motif} transform="translate(3,0)" fill="none" stroke="#FBF6EA" strokeOpacity=".75" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />
          </svg>
        );
      })}
    </div>
  );
}

// Spread four: a series as one world, and a shelf of classics.
export function WorldsLibrary() {
  return (
    <>
      <Page head={[W.running, W.tag]}>
        <h2>{W.title}</h2>
        <p>{W.body}</p>
        <div className="hp-fill"><WorldGraph /></div>
        <p className="hp-small">{W.legend}</p>
        <Note className="is-ph hp-t40" lines={W.note}><Ink kind="arrowR" delay={1.5} className="hp-worlds-arrow" /></Note>
      </Page>
      <Page head={[L.running, L.tag]}>
        <h2>{L.title}</h2>
        <p>{L.body}</p>
        <div className="hp-fill"><Shelf /></div>
        <div className="hp-sticky"><Text parts={L.sticky} /></div>
        <Note className="is-ph is-phone" lines={L.stickyPhone} />
      </Page>
    </>
  );
}
