import "../blog/blog.css";
import "./docs.css";
import { DOCS } from "../../messages";
import { PublicPage } from "../site/PublicPage";
import { isSignedIn } from "../site/session";
import { GUIDES, GuideSlug } from "./content";

// The user guide and the self-hosting guide, in the written pages' frame.
export default function Docs({ slug, signedIn = isSignedIn() }: { slug: GuideSlug; signedIn?: boolean }) {
  const doc = GUIDES[slug];
  return (
    <PublicPage title={doc.docTitle} signedIn={signedIn}>
      <div className="h-night">
        <div className="h-band h-legal-head">
          <h1>{doc.title}</h1>
          <p className="h-lede">{doc.description}</p>
        </div>
      </div>
      <article className="h-band h-legal h-prose h-doc">
        {doc.contents.length > 0 && (
          <nav className="h-contents" aria-label={DOCS.contents}>
            <h2>{DOCS.contents}</h2>
            <ul>{doc.contents.map((h) => <li key={h.id} className={`is-level${h.level}`}><a href={`#${h.id}`}>{h.text}</a></li>)}</ul>
          </nav>
        )}
        <div dangerouslySetInnerHTML={{ __html: doc.html }} />
      </article>
    </PublicPage>
  );
}
