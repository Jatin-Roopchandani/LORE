import { HOME } from "../../../messages";
import { Ink, Note, Page, Text } from "../marks";

const S = HOME.sealed, A = HOME.stop;
const label = { textAnchor: "middle", fontFamily: "'Newsreader Variable',Newsreader,serif", fontStyle: "italic", fontSize: 16, fill: "#6F6553" } as const;

// A book with its first two chapters open and the rest pressed shut under LORE's seal.
function SealedBook() {
  return (
    <svg className="hp-art" viewBox="0 0 420 340" role="img" aria-label={S.artLabel}>
      <ellipse cx="210" cy="312" rx="190" ry="14" fill="#3B3128" opacity=".12" />
      <path d="M28 62Q115 38 208 70V304Q115 274 28 296Z" fill="#FFFDF7" stroke="#C9BFA6" strokeWidth="1.5" />
      <path stroke="#A99F89" strokeWidth="3" strokeLinecap="round" fill="none"
        d="M52 104q60-13 132 6M52 126q60-13 132 6M52 148q60-13 132 6M52 170q60-13 132 6M52 192q60-13 132 6M52 214q60-13 132 6M52 236q60-13 96 0" />
      <text x="116" y="80" {...label}>{S.open}</text>
      <rect x="208" y="62" width="188" height="242" rx="4" fill="#F1EBDC" stroke="#C9BFA6" />
      <path stroke="#D3C9B1" strokeWidth="1" d="M376 66V300M381 66V300M386 66V300M391 66V300M212 291H392M212 296H392" />
      <text x="298" y="102" {...label}>{S.shut}</text>
      <path d="M208 168H396V204H208Z" fill="#24485E" />
      <path d="M208 172H396M208 200H396" stroke="#EBAA3C" strokeWidth="1.2" />
      <g transform="translate(298 186)">
        <path d="M0-37c11 0 14 6 23 9s15 9 13 19 2 19-6 26-9 16-20 17-19 4-27-3-18-9-18-20-4-19 4-27 8-17 18-18 6-3 13-3Z" fill="#9E3328" />
        <circle r="24" fill="none" stroke="#C4584A" strokeWidth="2" />
        <path fill="none" stroke="#F6D9C8" strokeWidth="2.2" strokeLinejoin="round" strokeLinecap="round"
          d="M0 14c-5-4-10-4-15-3V-3c5-1 10 0 15 3 5-3 10-4 15-3v14c-5-1-10-1-15 3ZM0 0v14M0-2v-14M0-2l-9-10M0-2l9-10" />
      </g>
      <path d="M196 56h24v70l-12-11-12 11Z" fill="#EBAA3C" />
    </svg>
  );
}

// Spread three: unread pages stay sealed, and an answer stops at the bookmark.
export function NoSpoilers() {
  return (
    <>
      <Page head={[S.running, S.tag]}>
        <h2>{S.title}</h2>
        <p>{S.body}</p>
        <div className="hp-fill"><SealedBook /></div>
        <Note className="is-ph hp-t56" lines={S.note}><Ink kind="arrowR" delay={1.8} className="hp-sealed-arrow" /></Note>
      </Page>
      <Page head={[A.running, A.tag]}>
        <h2>{A.title}</h2>
        <p>{A.body}</p>
        <div className="hp-fill is-mid">
          <div className="hp-chat hp-panel">
            <div className="hp-q">{A.question}</div>
            <div className="hp-ans"><Text parts={A.answer} /></div>
            <div className="hp-src">{A.source}</div>
            <div className="hp-sealed"><b>{A.sealedTitle}</b><br />{A.sealedBody}</div>
          </div>
        </div>
        <Note className="is-ph hp-t51" lines={A.note}><Ink kind="star" delay={2} className="hp-stop-star" /></Note>
      </Page>
    </>
  );
}
