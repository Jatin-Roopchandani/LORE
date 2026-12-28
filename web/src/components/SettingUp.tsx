import "./offer.css";
import { useState } from "react";
import { api, isError } from "../api";
import { refreshBookStatus } from "../bookStatus";
import { LIBRARY, OFFER } from "../messages";
import { useSetUp } from "../offer";
import { loadProgressOpen, saveProgressOpen } from "../readerStore";
import type { LibraryBook } from "../types";
import { isWorking } from "../useProcessingWatch";
import { BookStatus } from "./BookStatus";
import { Icon } from "./icons";

/** A book being set up: the Library's own progress (bar, step, time left, or what stopped it) under the page (`read`,
 *  where it folds to a small chip) or in the empty graph's place (`explore`). */
export function SettingUp({ book, context }: { book: LibraryBook; context: "read" | "explore" }) {
  const setUp = useSetUp();
  const [open, setOpen] = useState(loadProgressOpen);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Stopped until the reader does something: always shown in full.
  const stuck = !isWorking(book) && (book.job?.state === "waiting_key" || book.job?.state === "failed");
  const fold = (to: boolean) => { setOpen(to); saveProgressOpen(to); };
  const go = async () => {
    if (book.job?.state === "waiting_key") { setUp(null); return; }
    setBusy(true);
    setError(null);
    const r = await api.continueBook(book.id);
    if (isError(r)) setError(r.error.message || LIBRARY.startFailed);
    await refreshBookStatus();
    setBusy(false);
  };
  if (context === "read" && !open && !stuck)
    return <button className="book-chip" type="button" aria-expanded={false} onClick={() => fold(true)}>{chipText(book)}</button>;
  return (
    <div className={`setting-up setting-up-${context}`} role="region" aria-label={OFFER.progressLabel(book.title)}>
      <div className="setting-up-head">
        <strong>{OFFER.progressTitle} <em>{book.title}</em></strong>
        {context === "read" && !stuck && (
          <button className="tbtn icon" type="button" aria-label={OFFER.fold} title={OFFER.fold} aria-expanded onClick={() => fold(false)}><Icon name="close" /></button>
        )}
      </div>
      <BookStatus book={book} now={Date.now()} busy={busy} onGo={() => void go()} />
      {error && <p className="hint" role="alert">{error}</p>}
      {isWorking(book) && <p className="hint">{OFFER.keepReading}</p>}
    </div>
  );
}

function chipText(book: LibraryBook): string {
  const job = book.job;
  if (job?.state === "running")
    return OFFER.chip(LIBRARY.stage(job.stage), job.total > 1 ? Math.min(100, Math.round((job.done / job.total) * 100)) : null);
  return isWorking(book) ? OFFER.chipQueued : OFFER.chipPaused;
}
