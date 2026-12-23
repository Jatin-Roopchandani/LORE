import { HOME, SITE } from "../../../messages";
import { StartButton } from "../../site/StartButton";
import { Coffee, Ink, Note, Page } from "../marks";

const A = HOME.yourAi, H = HOME.selfHost;

// Spread five: the model you choose (or none), and running it all yourself.
export function YourAi({ signedIn }: { signedIn: boolean }) {
  return (
    <>
      <Page head={[A.running, A.tag]}>
        <h2>{A.title}</h2>
        <p>{A.body}</p>
        <div className="hp-fill is-mid">
          <div className="hp-stack hp-panel">
            {A.rows.map((r) => <div key={r.name} className="hp-mrow"><div><b>{r.name}</b>{r.how}</div><span>{r.badge}</span></div>)}
          </div>
        </div>
        <p className="hp-quiet">{A.mcp}</p>
        <Note className="is-ph hp-t54" lines={A.note}><Ink kind="arrowR" delay={1.5} className="hp-ai-arrow" /></Note>
      </Page>
      <Page head={[H.running, H.tag]}>
        <h2>{H.title}</h2>
        <p>{H.body}</p>
        <div className="hp-fill is-mid">
          <pre className="hp-code">
            <span>
              <i>{H.comment}</i>{"\n"}
              {H.commands.map((c) => <span key={c}><b>$</b> {c}{"\n"}</span>)}
              <i>{H.open}</i>
            </span>
          </pre>
        </div>
        <p className="hp-small">{H.local}</p>
        <p className="hp-ends">
          <StartButton signedIn={signedIn} className="lp-btn is-primary" />
          <a href={SITE.githubUrl}>{H.code}</a>
        </p>
        <Note className="is-ph hp-t44" lines={H.note}><Ink kind="heart" delay={2} className="hp-end-heart" /></Note>
        <Coffee className="is-high" />
      </Page>
    </>
  );
}
