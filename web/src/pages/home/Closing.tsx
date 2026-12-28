import { HOME, SITE } from "../../messages";
import { StartButton } from "../site/StartButton";

const A = HOME.after;

export function Closing({ signedIn }: { signedIn: boolean }) {
  return (
    <section className="hp-after" id="start" data-hp="after">
      <h2>{A.title}</h2>
      <p>{A.body}</p>
      <div className="hp-ctas">
        <StartButton signedIn={signedIn} className="lp-btn is-primary" />
        <a className="lp-btn" href={SITE.githubUrl}>{A.selfHost}</a>
      </div>
    </section>
  );
}
