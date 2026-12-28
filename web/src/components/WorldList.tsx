import { useId, useState } from "react";
import { LIBPAGE, WORLDS } from "../messages";
import { NO_WORLD } from "../libraryFilters";
import type { World } from "../types";
import { ALL_WORLDS } from "../worlds";
import { ActionMenu } from "./ActionMenu";
import { Modal } from "./Modal";

export interface WorldActions {
  create: (name: string) => Promise<string | null>;
  rename: (id: number, name: string) => Promise<string | null>;
  remove: (id: number) => Promise<string | null>;
}

/** The worlds as a filter (All, each world, books in none) and where they are managed: create, rename and delete (only an
 *  empty world can be deleted, after a confirmation). The server's reason for a refusal stays on screen. */
export function WorldList({ worlds, counts, total, selected, onSelect, actions }:
  { worlds: World[]; counts: Map<string, number>; total: number; selected: string; onSelect: (world: string) => void; actions: WorldActions }) {
  const uid = useId();
  const [renaming, setRenaming] = useState<number | null>(null);
  const [adding, setAdding] = useState(false);
  const [deleting, setDeleting] = useState<World | null>(null);
  const [error, setError] = useState<string | null>(null);
  const loose = counts.get(NO_WORLD) ?? 0;
  const run = async (call: () => Promise<string | null>, done: () => void) => {
    const refused = await call();
    setError(refused);
    if (!refused) done();
    return !refused;
  };
  const row = (key: string, label: string, count: number) => (
    <button type="button" className="world-btn" aria-pressed={selected === key} onClick={() => onSelect(key)}>
      <span className="world-name">{label}</span><span className="world-count">{count}</span>
    </button>
  );
  return (
    <section className="filter-group" aria-labelledby={`${uid}-h`}>
      <div className="filter-head">
        <h3 id={`${uid}-h`}>{LIBPAGE.worlds}</h3>
        <button type="button" className="linkbtn" aria-expanded={adding} onClick={() => { setAdding(!adding); setError(null); }}>{LIBPAGE.newWorld}</button>
      </div>
      {adding && (
        <WorldForm label={LIBPAGE.newWorldName} submit={LIBPAGE.create}
          onSubmit={(name) => run(() => actions.create(name), () => setAdding(false))} onCancel={() => { setAdding(false); setError(null); }} />
      )}
      <ul className="world-list" aria-label={LIBPAGE.worldList}>
        <li>{row(ALL_WORLDS, LIBPAGE.allWorlds, total)}</li>
        {worlds.map((w) => (
          <li key={w.id}>
            {renaming === w.id ? (
              <WorldForm label={WORLDS.renameInput(w.name)} submit={WORLDS.save} initial={w.name}
                onSubmit={(name) => run(() => actions.rename(w.id, name), () => setRenaming(null))} onCancel={() => { setRenaming(null); setError(null); }} />
            ) : (
              <div className="world-row">
                {row(String(w.id), w.name, counts.get(String(w.id)) ?? 0)}
                <ActionMenu label={LIBPAGE.worldMenu(w.name)} items={[
                  { id: "rename", label: WORLDS.rename, onSelect: () => { setRenaming(w.id); setError(null); } },
                  { id: "delete", label: LIBPAGE.delete, danger: true, disabled: (counts.get(String(w.id)) ?? 0) > 0, hint: WORLDS.deleteOnlyEmpty,
                    onSelect: () => { setDeleting(w); setError(null); } },
                ]} />
              </div>
            )}
          </li>
        ))}
        {loose > 0 && <li>{row(NO_WORLD, LIBPAGE.noWorld, loose)}</li>}
      </ul>
      {error && <p className="hint" role="alert">{error}</p>}
      {deleting && (
        <Modal title={WORLDS.deleteLabel(deleting.name)} alert onClose={() => setDeleting(null)}>
          <p>{WORLDS.deleteConfirm(deleting.name)}</p>
          <div className="row-end">
            <button className="tbtn" type="button" onClick={() => setDeleting(null)}>{WORLDS.cancel}</button>
            <button className="tbtn primary" type="button" data-autofocus
              onClick={async () => { const w = deleting; await run(() => actions.remove(w.id), () => { if (selected === String(w.id)) onSelect(ALL_WORLDS); }); setDeleting(null); }}>{WORLDS.deleteConfirmButton}</button>
          </div>
        </Modal>
      )}
    </section>
  );
}

/** A world's name, to create or rename it. Escape cancels, like the button. */
function WorldForm({ label, submit, initial = "", onSubmit, onCancel }:
  { label: string; submit: string; initial?: string; onSubmit: (name: string) => Promise<unknown>; onCancel: () => void }) {
  const [text, setText] = useState(initial);
  const name = text.trim();
  return (
    <form className="world-form" onSubmit={(e) => { e.preventDefault(); if (name) void onSubmit(name); }}
      onKeyDown={(e) => { if (e.key === "Escape") { e.stopPropagation(); onCancel(); } }}>
      <input type="text" aria-label={label} value={text} onChange={(e) => setText(e.target.value)} data-autofocus autoFocus />
      <button className="tbtn primary" type="submit" disabled={!name}>{submit}</button>
      <button className="tbtn" type="button" onClick={onCancel}>{WORLDS.cancel}</button>
    </form>
  );
}
