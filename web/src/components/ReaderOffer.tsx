import { useEffect, useState } from "react";
import { isUnstarted, offerDue, recordOpen, recordPage } from "../offer";
import type { LibraryBook } from "../types";
import { ProcessOffer } from "./ProcessOffer";
import { SettingUp } from "./SettingUp";

/** Under the page (in the layout, so it covers no text and the app bar never covers it), for a book that isn't set up: the offer (once it is due), or how setting it up is going.
 *  `page` counts the reader's page turns in this book. */
export function ReaderOffer({ book, page }: { book: LibraryBook; page: number }) {
  const unstarted = isUnstarted(book);
  const [due, setDue] = useState(false);
  // An opening, and each page read on: what decides when the card may show.
  useEffect(() => { recordOpen(book.id); setDue(offerDue(book.id)); }, [book.id]);
  useEffect(() => {
    if (!page) return;
    recordPage(book.id);
    setDue(offerDue(book.id));
  }, [page]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (unstarted) return due ? <ProcessOffer key={book.id} context="read" book={{ id: book.id, title: book.title }} /> : null;
  return book.status === "graphed" || book.job?.state === "done" ? null : <SettingUp book={book} context="read" />;
}
