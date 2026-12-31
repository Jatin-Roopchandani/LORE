import { useEffect, useRef, useState } from "react";
import { api, isError } from "../api";
import { OPDS, UPLOAD, WORLDS, uploadError } from "../messages";
import type { OpdsEntry, UploadError, UploadResult, World } from "../types";
import { worldForTitle } from "./FreeClassics";

const PER_BOOK = "per-book";
const DEBOUNCE_MS = 350;

// The Add book dialog's BookOrbit tab: search the configured OPDS catalogue and add an EPUB.
// The server fetches BookOrbit; this page never sees its credentials.
export function BookOrbit({ worlds, onAdded, onOpenBook }:
  { worlds: World[]; onAdded: (r: UploadResult) => void; onOpenBook: (bookId: string) => void }) {
  const [query, setQuery] = useState("");
  const [href, setHref] = useState("");
  const [world, setWorld] = useState(PER_BOOK);
  const [entries, setEntries] = useState<OpdsEntry[] | null>(null);
  const [note, setNote] = useState(OPDS.loading);
  const [searching, setSearching] = useState(false);
  const [adding, setAdding] = useState<string | null>(null);
  const [failure, setFailure] = useState<{ href: string; error: UploadError } | null>(null);
  const alive = useRef(true);
  const seq = useRef(0);
  useEffect(() => () => { alive.current = false; }, []);

  const run = async (q: string, page: string) => {
    const mine = ++seq.current;
    setSearching(true);
    const r = await api.listOpds(q.trim(), page);
    if (mine !== seq.current || !alive.current) return;
    setSearching(false);
    if (isError(r)) {
      setEntries(null);
      setNote(r.error.code === "opds_unauthorized" ? OPDS.unauthorized : OPDS.failed);
      return;
    }
    setEntries(r.entries);
    if (!r.entries.length) setNote(q.trim() ? OPDS.noResults : OPDS.empty);
    else setNote(OPDS.results(r.entries.length));
  };

  useEffect(() => {
    const t = setTimeout(() => { void run(query, href); }, query ? DEBOUNCE_MS : 0);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [query, href]);

  const add = async (book: OpdsEntry) => {
    if (adding !== null || !book.download) return;
    setAdding(book.href); setFailure(null);
    const target = world === PER_BOOK ? worldForTitle(book.title) : world;
    const r = await api.addOpds(book.download, target);
    if (!alive.current) return;
    setAdding(null);
    if ("error" in r) { setFailure({ href: book.href, error: r as UploadError }); return; }
    onAdded(r);
  };

  return (
    <div className="classics">
      <p className="hint">{OPDS.intro}</p>
      <form role="search" className="classics-search" onSubmit={(e) => { e.preventDefault(); void run(query, href); }}>
        <label htmlFor="opds-q">{OPDS.searchLabel}</label>
        <div className="classics-row">
          <input id="opds-q" type="search" value={query} placeholder={OPDS.searchPlaceholder}
            autoComplete="off" maxLength={200} onChange={(e) => setQuery(e.target.value)} />
          <button className="tbtn" type="submit" disabled={searching}>{searching ? OPDS.searching : OPDS.search}</button>
        </div>
      </form>
      {href && (
        <button className="linkbtn" type="button" onClick={() => { setHref(""); setQuery(""); }}>{OPDS.back}</button>
      )}
      <div className="addworld">
        <label htmlFor="opds-world">{OPDS.worldLabel}</label>
        <select id="opds-world" value={world} disabled={adding !== null} onChange={(e) => setWorld(e.target.value)}>
          <option value={PER_BOOK}>{OPDS.worldPerBook}</option>
          {worlds.map((w) => <option key={w.id} value={String(w.id)}>{w.name}</option>)}
        </select>
        <p className="hint">{WORLDS.addWorldHint}</p>
      </div>
      <p className="hint" role="status" aria-live="polite">{note}</p>
      {entries && entries.length > 0 && (
        <ul className="classics-results" aria-label={OPDS.tab}>
          {entries.map((b) => (
            <li key={b.id || b.href} className="classics-item">
              <div className="classics-text">
                <strong>{b.title}</strong>
                <span className="meta">{OPDS.byline(b.authors.length ? b.authors : [OPDS.unknownAuthor])}</span>
                {failure?.href === b.href && (
                  <span className="hint upload-error" role="alert">
                    {uploadError(failure.error.error)}
                    {failure.error.error.code === "already_added" && failure.error.book_id && (
                      <> <button className="linkbtn" type="button" onClick={() => onOpenBook(failure.error.book_id!)}>{UPLOAD.openLibrary}</button></>
                    )}
                  </span>
                )}
              </div>
              {b.kind === "book" ? (
                <button className="tbtn primary" type="button" disabled={adding !== null} aria-busy={adding === b.href}
                  aria-label={OPDS.addLabel(b.title)} onClick={() => add(b)}>
                  {adding === b.href ? OPDS.adding : OPDS.add}
                </button>
              ) : (
                <button className="tbtn" type="button" disabled={adding !== null}
                  aria-label={OPDS.openLabel(b.title)} onClick={() => { setQuery(""); setHref(b.href); }}>
                  {OPDS.open}
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      <p className="hint">{OPDS.note}</p>
    </div>
  );
}
