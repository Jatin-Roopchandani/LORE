import { HOME } from "../../../messages";
import { StartButton } from "../../site/StartButton";
import { NODES, ON_AT_FIRST } from "../graphData";
import { Ink, Note, Page, Text } from "../marks";
import { StoryMap } from "../StoryMap";

const S = HOME.story, M = HOME.map;

// Spread one: the story's first lines, and the map that grows from its names.
export function Story({ signedIn }: { signedIn: boolean }) {
  const [first, second, third, fourth] = S.paragraphs;
  return (
    <>
      <Page head={[S.book, S.chapter]} className="is-shown is-left">
        <h1>{S.headline}<br /><em>{S.headlineAccent}</em></h1>
        <p className="hp-lede">{S.lede}</p>
        <div className="hp-story hp-fill">
          <p className="hp-anch"><Note className="is-hop" lines={S.notes.hop} /><Text parts={first} /></p>
          <p className="hp-anch"><Note lines={S.notes.meet} /><Text parts={second} /></p>
          <p className="hp-anch"><Text parts={third} /><Note className="is-ph" lines={S.notes.knows} /></p>
          <p><Text parts={fourth} /></p>
        </div>
        <div className="hp-act">
          <StartButton signedIn={signedIn} className="lp-btn is-primary" />
          <span className="hp-meter" aria-hidden="true">
            {NODES.map((n, i) => <i key={n.id} data-hp="meter" className={i < ON_AT_FIRST.length ? "is-on" : undefined} />)}
          </span>
          <span><span className="hp-wide">{S.scrollOr}</span><span className="hp-narrow">{S.tap}</span>{S.aName}</span>
          <button type="button" className="hp-link" data-hp="map-all">{S.mapPage}</button>
        </div>
        <div className="hp-strip hp-strip-type" role="group" aria-label={S.stripLabel}><StoryMap strip /></div>
        <Ink kind="star" delay={0.9} className="hp-star-mark" />
      </Page>
      <Page head={[M.running, M.chapter]}>
        <div className="hp-fill hp-full hp-full-type" role="group" aria-label={M.label}><StoryMap /></div>
        <p className="hp-caption">{M.caption}</p>
        <div className="hp-sample">{M.sample}</div>
        <Note className="is-later is-trouble" hp="trouble" lines={M.notes.trouble}><Ink kind="arrowL" delay={0.6} className="hp-trouble-arrow" /></Note>
        <Note className="is-ph hp-t67" lines={M.notes.lost} />
      </Page>
    </>
  );
}
