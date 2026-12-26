import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, authApi, isError, onKeyProblem } from "./api";
import { StoryChaptersContext, storyChaptersOf } from "./chapters";
import { isNarrow } from "./narrow";
import { useChrome } from "./useChrome";
import { useNav } from "./useNav";
import { ChatPane } from "./components/ChatPane";
import { Modal } from "./components/Modal";
import { ProcessFlow } from "./components/ProcessFlow";
import { ReadyToast } from "./components/ReadyToast";
import { NoteSlot } from "./components/NoteSlot";
import { GraphPane } from "./components/GraphPane";
import { QuickSwitcher } from "./components/QuickSwitcher";
import { Reader, type ReadSelection } from "./components/Reader";
import { contextOf } from "./components/ChatPane";
import { ReaderLinkContext, type ReaderTarget } from "./readerLink";
import { loadChatOpen, loadMode, loadReadChat, saveChatOpen, saveMode, saveReadChat, loadLastBook, type Mode } from "./readerStore";
import { LibraryPage } from "./components/LibraryPage";
import { TopBar } from "./components/TopBar";
import { closeLibrary, useIsLibrary } from "./libraryRoute";
import { errorMessage, HISTORY, LOADING, OFFER, READER } from "./messages";
import { Loading } from "./components/Loading";
import { ProgressChoice } from "./components/ProgressChoice";
import { undecided } from "./progress";
import { scopeGroups } from "./scope";
import { isUnstarted, offerBookOf, SetUpContext, type OfferBook } from "./offer";
import { isMulti } from "./routing";
import { applyMotion, loadInternals, loadMotion, saveInternals } from "./settings";
import { applyTheme, loadTheme } from "./theme";
import type { ApiError, Book, LibraryBook, ReadingPositionData, SubgraphData, UploadResult, World } from "./types";
import { useAsk } from "./useAsk";
import { unprocessedBooks, useBookStatus } from "./bookStatus";
import { useProcessingWatch } from "./useProcessingWatch";
import { loadWorld, resolveWorld, saveWorld } from "./worlds";

export default function App() {
  // Multi-user: ask who we are once, so a lost or stale CSRF cookie is re-issued before the first POST.
  useEffect(() => { if (isMulti()) void authApi.me(); }, []);
  return <ReadingApp />;
}

function ReadingApp() {
  // The remembered world choice; the list of worlds (null while loading) can still overrule it.
  const [stored, setStored] = useState<string | null>(() => loadWorld());
  const [worlds, setWorlds] = useState<World[] | null>(null);
  const world = resolveWorld(stored, worlds);
  const chooseWorld = useCallback((w: string) => { setStored(w); saveWorld(w); }, []);
  const ask = useAsk(world, chooseWorld);
  const [books, setBooks] = useState<Book[]>([]);
  // Whether the books have been read at least once: until then nothing says what the library holds. An error when they
  // couldn't be.
  const [shelfRead, setShelfRead] = useState<boolean | ApiError>(false);
  // Internals: the server's default (lore.toml; always off in multi mode), unless this browser chose otherwise in
  // Settings, Reading (local mode only).
  const [serverInternals, setServerInternals] = useState(true);
  const [internalsChoice, setInternalsChoice] = useState<boolean | null>(() => (isMulti() ? null : loadInternals()));
  const showInternals = isMulti() ? false : internalsChoice ?? serverInternals;
  const chooseInternals = useCallback((on: boolean) => { saveInternals(on); setInternalsChoice(on); }, []);
  const [hiddenBooks, setHiddenBooks] = useState<Set<string>>(new Set());
  const [hoverChunks, setHoverChunks] = useState<string[]>([]);
  // The deep answer's section being read (for the graph), tagged with its ask so a new one starts with none.
  const [reading, setReading] = useState<{ run: number; index: number | null }>({ run: -1, index: null });
  const [refreshKey, setRefreshKey] = useState(0);
  const [resetsAt, setResetsAt] = useState<string | undefined>();
  // The library overview, fetched once for both panes: undefined while loading, null if unavailable or empty.
  const [overview, setOverview] = useState<SubgraphData | null | undefined>();
  // Bumped when the Library panel changed the worlds or moved a book.
  const [libraryVersion, setLibraryVersion] = useState(0);
  // Bumped when the reading position changed: the book list, the overview and the open panels refetch under it.
  const [positionVersion, setPositionVersion] = useState(0);
  const storyChapters = useMemo(() => storyChaptersOf(books), [books]);
  const positionChanged = useCallback(() => setPositionVersion((v) => v + 1), []);
  // Whether the reading progress holds anything back: the ask box then offers to show spoilers for one question.
  const [limited, setLimited] = useState(false);
  // The reading progress of the worlds shown; null while it is being read.
  const [lists, setLists] = useState<ReadingPositionData[] | null>(null);
  // Ctrl/Cmd+K opens the quick switcher; the chat panel has the History view.
  const [quickOpen, setQuickOpen] = useState(false);
  const closeQuick = useCallback(() => setQuickOpen(false), []);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === "k") { e.preventDefault(); setQuickOpen((o) => !o); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  // The shell: Explore (the graph) or Read (the books), and the chat panel, collapsible in both and remembered.
  // With no choice remembered, a library with something set up opens on its graph; a fresh one on Read.
  const [chosenMode, setMode] = useState<Mode | null>(() => loadMode());
  const mode: Mode = chosenMode ?? "explore";
  // Explore keeps the chat beside the graph; Read keeps it out of the way (it slides over the page when asked for).
  const [exploreChat, setExploreChat] = useState(() => !isNarrow() && loadChatOpen(typeof window === "undefined" || window.innerWidth > 900));
  const [readChat, setReadChat] = useState(() => !isNarrow() && loadReadChat());
  // The Library is a page of its own (its address says so); Explore and Read are what the app returns to.
  const inLibrary = useIsLibrary();
  const chatOpen = mode === "read" ? readChat : exploreChat;
  const { hidden: barHidden, setHidden: setBarHidden, reset: hideBar } = useChrome(mode === "read", shelfRead !== false && !books.length);
  const nav = useNav();
  const [barSlot, setBarSlot] = useState<HTMLElement | null>(null);
  const [readBook, setReadBook] = useState<string | null>(null);
  const [readerTarget, setReaderTarget] = useState<ReaderTarget | null>(null);
  const [attached, setAttached] = useState<ReadSelection | null>(null);
  const chooseMode = useCallback((m: Mode) => { setMode(m); saveMode(m); hideBar(); }, [hideBar]);
  useEffect(() => {
    if (chosenMode === null && shelfRead === true) setMode(books.some((b) => b.status === "graphed") ? "explore" : "read");
  }, [chosenMode, shelfRead, books]);
  const modeRef = useRef(mode);
  modeRef.current = mode;
  const setChat = useCallback((open: boolean) => {
    // On a phone the chat is a sheet that always starts closed; what it does there is not saved over the desktop choice.
    const keep = !isNarrow();
    if (modeRef.current === "read") { setReadChat(open); if (keep) saveReadChat(open); } else { setExploreChat(open); if (keep) saveChatOpen(open); }
  }, []);
  const chatRef = useRef(chatOpen);
  chatRef.current = chatOpen;
  const toggleChat = useCallback(() => setChat(!chatRef.current), [setChat]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key === "\\") { e.preventDefault(); toggleChat(); }
      // Esc puts the chat away in Read (unless it is stopping an answer, which Esc in the ask box does first).
      else if (e.key === "Escape" && !e.defaultPrevented && modeRef.current === "read" && chatRef.current) setChat(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [toggleChat, setChat]);
  // A citation: Read, at that chapter and passage.
  const openInReader = useCallback((t: ReaderTarget) => { setReaderTarget({ ...t, nonce: Date.now() }); chooseMode("read"); }, [chooseMode]);
  const focusAsk = () => setTimeout(() => document.getElementById("ask-input")?.focus(), 0);
  // A book just added: Read, in its world.
  const readAdded = (r: UploadResult) => {
    if (r.world && world !== "all") switchWorld(String(r.world.id));
    setReaderTarget({ bookId: r.book_id, seq: -1, nonce: Date.now() });
    closeLibrary();
    chooseMode("read");
  };
  // From the Library page: Read opens the book where the reader left off (no chapter is named, so the Reader resumes).
  const readBookFromLibrary = useCallback((book: LibraryBook) => {
    setReaderTarget({ bookId: book.id, seq: -1, nonce: Date.now() });
    closeLibrary();
    chooseMode("read");
  }, [chooseMode]);
  // "Ask about this": the chat opens with the passage attached, for the reader to type the question.
  const askAbout = useCallback((s: ReadSelection) => { setAttached(s); setChat(true); focusAsk(); }, [setChat]);
  useEffect(() => { applyTheme(loadTheme()); applyMotion(loadMotion()); }, []);
  useEffect(() => {
    api.settings().then((s) => { if (!isError(s)) setServerInternals(s.show_internals); });
  }, []);
  useEffect(() => {
    api.worlds().then((w) => { if (!isError(w) && Array.isArray(w)) setWorlds(w); });
  }, [libraryVersion]);
  // The graph follows the world: switching worlds refetches the books and the overview. A reply for a
  // world that has since been left is dropped.
  useEffect(() => {
    let live = true;
    api.library(world).then((l) => { if (!live) return; 
      if (!isError(l)) { setBooks(l.books); setShelfRead(true); }
      // `no_graph`: a library nothing was ever added to.
      else setShelfRead((read) => read === true || l.error.code === "no_graph" || l.error);
    });
    api.overview(world).then((o) => { if (live) setOverview(!isError(o) && Array.isArray(o.nodes) && o.nodes.length ? o : null); });
    return () => { live = false; };
  }, [world, libraryVersion, positionVersion]);
  // A person changing the world starts afresh: the old answer's graph belongs to the other world.
  const switchWorld = useCallback((w: string) => {
    if (w === world) return;
    setOverview(undefined);
    setHiddenBooks(new Set());
    ask.clear();
    chooseWorld(w);
  }, [world, ask.clear, chooseWorld]);
  useEffect(() => {
    // "interrupted" and "stopped" too: a dropped or stopped stream may still have spent requests.
    if (ask.state.status === "idle" || ask.state.status === "running") return;
    setRefreshKey((k) => k + 1);
    api.quota().then((q) => { if (!isError(q)) setResetsAt(q.resets_at); });
  }, [ask.state.status]);
    // A fresh start: no answer (so the graph returns to the library), and the ask box ready to type in.
  const newQuestion = useCallback(() => {
    ask.clear();
    setTimeout(() => document.getElementById("ask-input")?.focus(), 0);
  }, [ask.clear]);
  // Books in this world (any world, under all worlds) still being processed: the ask box says so before a question.
  // Read when an answer ends or the library changes; the open Library's polls keep it current.
  const bookStatus = useBookStatus(`${refreshKey}:${libraryVersion}`);
  const pending = useMemo(() => unprocessedBooks(bookStatus, world, worlds), [bookStatus, world, worlds]);
  const libraryChanged = useCallback(() => setLibraryVersion((v) => v + 1), []);
  // The set-up flow: open for a book, or (null) to connect a model; closed when undefined.
  const [flow, setFlow] = useState<OfferBook | null | undefined>();
  const setUp = useCallback((book: OfferBook | null) => setFlow(book), []);
  const closeFlow = useCallback(() => setFlow(undefined), []);
  // A Continue or a move answered key_required or key_invalid (an ask shows the offer in the answer's place).
  useEffect(() => (isMulti() ? onKeyProblem(() => setFlow((f) => (f === undefined ? null : f))) : undefined), []);
  // A book just set up: said at once, but in Read only as the reader turns the page (and gone on the turn after).
  const [ready, setReady] = useState<{ title: string; shown: boolean } | null>(null);
  const inRead = mode === "read" && !inLibrary;
  const onReady = useCallback((b: LibraryBook) => {
    setReady({ title: b.title, shown: false });
    libraryChanged();
  }, [libraryChanged]);
  const started = useProcessingWatch(bookStatus, inLibrary, onReady);
  const onPage = useCallback(() => setReady((r) => r && (r.shown ? null : { ...r, shown: true })), []);
  // What can't be answered about yet, when nothing in scope is ready: the books being set up (the reader's first), or
  // the offer to set the reader's book up; else the sample (which needs the reader's key to be asked about).
  const { offer, settingUp } = useMemo((): { offer: OfferBook | null; settingUp: LibraryBook[] } => {
    const scope = scopeGroups(books, worlds ?? [], world).flatMap((g) => g.books).filter((b) => !hiddenBooks.has(b.id));
    if (scope.length && !scope.some((b) => b.status === "graphed")) {
      // Not known yet whether any of them is being set up.
      if (!bookStatus) return { offer: null, settingUp: [] };
      const unstarted = scope.filter((b) => bookStatus.books.every((s) => s.id !== b.id || isUnstarted(s)));
      const reading = readBook ?? loadLastBook();
      const mine = unstarted.find((x) => x.id === reading);
      const first = (b: LibraryBook) => (b.id === reading ? 0 : 1);
      const running = pending.filter((p) => scope.some((b) => b.id === p.id)).sort((a, b) => first(a) - first(b));
      if (running.length && !mine) return { offer: null, settingUp: running };
      const b = mine ?? unstarted[0];
      return { offer: b ? offerBookOf(b) : null, settingUp: [] };
    }
    const sample = bookStatus?.books.find((s) => s.is_sample && books.some((b) => b.id === s.id));
    return { offer: sample ? offerBookOf(sample) : null, settingUp: [] };
  }, [books, bookStatus, pending, readBook, worlds, world, hiddenBooks]);
  // Books that could be asked about but whose reader hasn't said how far they are: that comes before the chat and the graph.
  const unsaid = useMemo(() => undecided(lists ?? [], new Set(books.filter((b) => b.status === "graphed" && !hiddenBooks.has(b.id)).map((b) => b.id))),
    [lists, books, hiddenBooks]);
  const choice = unsaid.length ? <ProgressChoice key={unsaid.map((u) => u.book.id).join()} books={unsaid} onDone={positionChanged} /> : null;
  // "What is this?": asked at once, with the passage as context (or kept attached, when the choice comes first).
  const whatIsThis = useCallback((s: ReadSelection) => {
    setChat(true);
    if (unsaid.length) { setAttached(s); return; }
    setAttached(null);
    ask.ask(READER.whatIsQuestion(s.quote.length > 160 ? `${s.quote.slice(0, 157)}\u2026` : s.quote), undefined, undefined, contextOf(s));
  }, [ask.ask, setChat, unsaid.length]);
  // From the Library page: the graph shows this book alone, in its world; "Ask" also opens the chat on it.
  const focusOnBook = useCallback((book: LibraryBook, ask: boolean) => {
    const home = worlds?.find((w) => w.name === book.world);
    if (home) {
      switchWorld(String(home.id));
      setHiddenBooks(new Set(home.books.map((b) => b.id).filter((id) => id !== book.id)));
    }
    closeLibrary();
    chooseMode("explore");
    if (ask) { setChat(true); focusAsk(); }
  }, [worlds, switchWorld, chooseMode, setChat]);
  const graphed = books.filter((b) => b.status === "graphed");
  const noBooks = graphed.length > 0 && graphed.every((b) => hiddenBooks.has(b.id));
  const readyNote = ready && (ready.shown || !inRead) ? (
    <ReadyToast title={ready.title} onClose={() => setReady(null)} onAsk={() => { setReady(null); closeLibrary(); setChat(true); focusAsk(); }} />
  ) : null;
  if (chosenMode === null && !shelfRead) return <Loading screen label={LOADING.app} />;
  return (
    <SetUpContext.Provider value={setUp}>
    <div className={`app${mode === "read" && !inLibrary ? " reading" : ""}${mode === "read" && !inLibrary && barHidden ? " bar-hidden" : ""}`}>
      {mode === "read" && !inLibrary && <div className="bar-hover" onMouseEnter={() => setBarHidden(false)} />}
      <TopBar readBook={mode === "read" ? readBook : null} books={books} hiddenBooks={hiddenBooks} onBooksChange={setHiddenBooks} showInternals={showInternals} refreshKey={refreshKey}
        worlds={worlds ?? []} world={world} onWorldChange={switchWorld} onLibraryChange={libraryChanged} onReadAdded={readAdded} onPositionChange={positionChanged}
        libraryKey={libraryVersion} positionKey={positionVersion} onLimited={setLimited} onLists={setLists}
        mode={mode} onMode={chooseMode} chatOpen={chatOpen} onToggleChat={toggleChat}
        depth={ask.depth} onDepth={ask.setDepth} onShowInternals={chooseInternals} nav={nav} onSlot={setBarSlot} />
      {ask.importable > 0 && (
        <div className="import-offer" role="status">
          <span>{HISTORY.importOffer(ask.importable)}</span>
          <button className="tbtn primary" type="button" onClick={() => void ask.importLocal()}>{HISTORY.importYes}</button>
          <button className="tbtn" type="button" onClick={ask.declineImport}>{HISTORY.importNo}</button>
        </div>
      )}
      {!inRead && readyNote && <NoteSlot>{readyNote}</NoteSlot>}
      {inLibrary ? (
        <LibraryPage showInternals={showInternals} onChange={libraryChanged}
          onRead={readBookFromLibrary} onAsk={(b) => focusOnBook(b, true)} onGraph={(b) => focusOnBook(b, false)} />
      ) : shelfRead === false || (shelfRead === true && !books.length && bookStatus === undefined) ? <Loading screen label={LOADING.app} />
      : shelfRead !== true ? (
        <div className="shelf-empty app-failed" role="alert">
          <p>{errorMessage(shelfRead, { showInternals }).text}</p>
          <button className="tbtn primary" type="button" onClick={() => { setShelfRead(false); libraryChanged(); }}>{READER.retry}</button>
        </div>
      ) : mode === "explore" && lists === null && graphed.length ? <Loading screen label={LOADING.graph} />
      : mode === "explore" && choice ? <div className="choosing">{choice}</div>
      : (<>
      <StoryChaptersContext.Provider value={storyChapters}>
      <ReaderLinkContext.Provider value={openInReader}>
      <div className={`panes${mode === "read" ? " read" : ""}${chatOpen ? "" : " chat-closed"}`}>
        <ChatPane history={{ items: ask.history, current: ask.current, world, worlds: worlds ?? [], onReplay: ask.replay, onDelete: ask.remove, onClear: ask.clearHistory, onNew: newQuestion }} attached={attached} onDetach={() => setAttached(null)} onClose={() => setChat(false)} ask={ask} limited={limited} pending={pending} showInternals={showInternals} resetsAt={resetsAt} onHoverChunks={setHoverChunks} overview={overview} offer={offer} settingUp={settingUp} choice={choice}
          onSection={(index) => setReading((r) => (r.run === ask.run && r.index === index ? r : { run: ask.run, index }))} />
        <GraphPane key={ask.run} state={ask.state} hiddenBooks={hiddenBooks} hoverChunks={hoverChunks} noBooks={noBooks} books={books} overview={overview} world={world} positionVersion={positionVersion} onAsk={ask.ask}
          section={reading.run === ask.run ? reading.index : null} offer={offer} settingUp={settingUp[0] ?? null} />
        {mode === "read" && <Reader books={books} worlds={worlds ?? []} target={readerTarget} onAsk={askAbout} onWhat={whatIsThis} onPositionChange={positionChanged} onChrome={setBarHidden} chromeHidden={barHidden} barSlot={barSlot} onBook={setReadBook}
          status={bookStatus} onShelfChange={libraryChanged} onPage={onPage} note={readyNote} />}
      </div>
      {mode === "read" && !chatOpen && graphed.length > 0 && <button className="chat-fab" type="button" aria-label={READER.openChat} aria-keyshortcuts="Control+\ Meta+\" onClick={() => { setChat(true); focusAsk(); }}>{READER.openChatShort}</button>}
      </ReaderLinkContext.Provider>
      </StoryChaptersContext.Provider>
      </>)}
      {flow !== undefined && (
        <Modal title={OFFER.title} onClose={closeFlow} className="flow">
          <ProcessFlow book={flow} onClose={closeFlow} onStarted={(b) => started(b.id)} />
        </Modal>
      )}
      {quickOpen && <QuickSwitcher items={ask.history} onReplay={ask.replay} onAsk={(q) => ask.ask(q)} onClose={closeQuick} />}
    </div>
    </SetUpContext.Provider>
  );
}
