import "./progress-choice.css";
import { useState } from "react";
import { api, isError } from "../api";
import { POSITION } from "../messages";
import { chapterOf, startingAt, type Undecided } from "../progress";
import { loadPlace } from "../readerStore";
import type { ProgressState } from "../types";

/** Asked once, before the chat or the graph shows anything: how much of these books the reader has read. A book counts
 *  as finished until its reader says otherwise, which would spoil one just begun. `onDone` once it is stored. */
export function ProgressChoice({ books, onDone }: { books: Undecided[]; onDone: () => void }) {
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  // Where each was left in Read here. A lone book never opened starts at its first chapter; of several, the ones never
  // opened haven't been started.
  const opened = books.map((b) => ({ ...b, place: loadPlace(b.book.id)?.seq }));
  const reading = books.length === 1 ? opened : opened.filter((b) => b.place !== undefined);
  const save = async (changes: { world: string; id: string; state: ProgressState; chapter?: number }[]) => {
    setBusy(true); setFailed(false);
    for (const { world, id, ...change } of changes) {
      const r = await api.setReadingPosition(world, { change: { book_id: id, ...change } });
      if (isError(r)) { setBusy(false); setFailed(true); return; }
    }
    onDone();
  };
  // The books being read go last: the server fills in the series around them (the earlier ones finished).
  const readOnly = () => save([
    ...opened.filter((b) => !reading.includes(b)).map((b) => ({ world: b.world, id: b.book.id, state: "not_started" as const })),
    ...reading.map((b) => ({ world: b.world, id: b.book.id, state: "reading" as const, chapter: startingAt(b.book, b.place) }))]);
  const everything = () => save(books.map((b) => ({ world: b.world, id: b.book.id, state: "finished" as const })));
  const first = reading[0];
  const at = first && chapterOf(first.book, startingAt(first.book, first.place));
  return (
    <section className="progress-choice" aria-label={POSITION.askLabel}>
      <h2>{books.length === 1 ? POSITION.askOne(books[0].book.title) : POSITION.askMany(books.length)}</h2>
      <p>{POSITION.askLead}</p>
      <button type="button" className="choice" disabled={busy} onClick={() => void readOnly()}>
        <strong>{POSITION.askRead}</strong>
        <span>{!first ? POSITION.askReadNone : books.length === 1 ? POSITION.askReadHint(at) : POSITION.askReadHintMany}</span>
      </button>
      <button type="button" className="choice" disabled={busy} onClick={() => void everything()}>
        <strong>{books.length === 1 ? POSITION.askAll : POSITION.askAllMany}</strong>
        <span>{POSITION.askAllHint}</span>
      </button>
      {failed && <p className="note" role="alert">{POSITION.failed}</p>}
      <p className="hint">{POSITION.askLater}</p>
    </section>
  );
}
