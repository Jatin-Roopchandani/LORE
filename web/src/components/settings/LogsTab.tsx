import { useCallback, useEffect, useRef, useState } from "react";
import { api, isError } from "../../api";
import { getLocale } from "../../i18n/locale";
import { LOGS, SETTINGS } from "../../messages";
import type { AppLogEntry, LogCategory, LogLevel } from "../../types";

type CategoryFilter = LogCategory | "all";
type LevelFilter = LogLevel | "all";

const CATEGORY_OPTIONS: CategoryFilter[] = ["all", "api", "epub", "auth", "system"];
const LEVEL_OPTIONS: LevelFilter[] = ["all", "error", "warning", "info"];
const PAGE_SIZE = 100;
const AUTO_REFRESH_MS = 5000;

function formatTime(iso: string): string {
  try {
    const d = new Date(iso);
    return d.toLocaleTimeString(getLocale(), { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  } catch {
    return iso;
  }
}

function formatFullTime(iso: string): string {
  try {
    return new Date(iso).toLocaleString(getLocale());
  } catch {
    return iso;
  }
}

function formatForCopy(entries: AppLogEntry[]): string {
  return entries.map((e) => {
    const head = `[${e.created_at}] [${e.level.toUpperCase()}] [${e.category}/${e.source}]${e.request_id ? ` [req ${e.request_id}]` : ""} ${e.message}`;
    return e.detail ? `${head}\n${JSON.stringify(e.detail, null, 2)}` : head;
  }).join("\n");
}

// Settings -> Logs: inspect API results and errors, EPUB reading & book processing, login/auth events, and system logs.
export function LogsTab({ multi }: { multi: boolean }) {
  const [category, setCategory] = useState<CategoryFilter>("all");
  const [level, setLevel] = useState<LevelFilter>("all");
  const [query, setQuery] = useState("");
  const [entries, setEntries] = useState<AppLogEntry[]>([]);
  const [hasMore, setHasMore] = useState(false);
  const [scope, setScope] = useState<"all" | "user" | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [problem, setProblem] = useState("");
  const [note, setNote] = useState("");
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [copied, setCopied] = useState(false);
  const [confirmClear, setConfirmClear] = useState(false);
  const [clearing, setClearing] = useState(false);
  const reqSeq = useRef(0);

  const load = useCallback(async (opts?: { silent?: boolean; before?: number }) => {
    const seq = ++reqSeq.current;
    if (opts?.before) setLoadingMore(true);
    else if (!opts?.silent) setLoading(true);
    const r = await api.logs({
      category,
      level,
      q: query || undefined,
      limit: PAGE_SIZE,
      before: opts?.before,
    });
    if (seq !== reqSeq.current) return;
    setLoading(false);
    setLoadingMore(false);
    if (isError(r)) {
      setProblem(LOGS.loadFailed);
      return;
    }
    setProblem("");
    setScope(r.scope);
    setHasMore(r.has_more);
    if (opts?.before) {
      setEntries((prev) => {
        const seen = new Set(prev.map((x) => x.id));
        return [...prev, ...r.logs.filter((x) => !seen.has(x.id))];
      });
    } else {
      setEntries(r.logs);
    }
  }, [category, level, query]);

  useEffect(() => {
    const t = setTimeout(() => { void load(); }, query ? 180 : 0);
    return () => clearTimeout(t);
  }, [load, query]);

  useEffect(() => {
    if (!autoRefresh) return;
    const t = setInterval(() => { void load({ silent: true }); }, AUTO_REFRESH_MS);
    return () => clearInterval(t);
  }, [autoRefresh, load]);

  const copyLogs = () => {
    if (!entries.length) return;
    try {
      navigator.clipboard.writeText(formatForCopy(entries)).then(() => {
        setCopied(true);
        setTimeout(() => setCopied(false), 1400);
      }, () => {});
    } catch { /* clipboard unavailable */ }
  };

  const clear = async () => {
    setClearing(true);
    setProblem("");
    setNote("");
    const r = await api.clearLogs();
    setClearing(false);
    setConfirmClear(false);
    if (isError(r)) {
      setProblem(LOGS.clearFailed);
      return;
    }
    setEntries([]);
    setHasMore(false);
    setNote(LOGS.cleared(r.cleared));
  };

  const filtered = category !== "all" || level !== "all" || query.trim() !== "";
  const oldestId = entries.length ? entries[entries.length - 1].id : undefined;

  return (
    <div className="logs-tab">
      <div className="logs-controls">
        <div className="logs-filters">
          <div className="logs-pills" role="group" aria-label={LOGS.categoryLabel}>
            {CATEGORY_OPTIONS.map((c) => (
              <button
                key={c}
                type="button"
                className={`logs-pill${category === c ? " on" : ""}`}
                aria-pressed={category === c}
                onClick={() => { setConfirmClear(false); setCategory(c); }}
              >
                {LOGS.categories[c]}
              </button>
            ))}
          </div>
          <div className="logs-level-select">
            <select
              aria-label={LOGS.levelLabel}
              value={level}
              onChange={(e) => { setConfirmClear(false); setLevel(e.target.value as LevelFilter); }}
            >
              {LEVEL_OPTIONS.map((l) => (
                <option key={l} value={l}>{LOGS.levels[l]}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="logs-search-row">
          <input
            type="search"
            className="logs-search"
            aria-label={LOGS.searchLabel}
            placeholder={LOGS.searchPlaceholder}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button
            type="button"
            className="tbtn"
            disabled={loading}
            onClick={() => { setNote(""); void load(); }}
          >
            {loading ? LOGS.refreshing : LOGS.refresh}
          </button>
          <label className="logs-auto">
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
            />
            <span>{LOGS.autoRefresh}</span>
          </label>
        </div>

        <div className="logs-toolbar-meta">
          <span className="hint">
            {LOGS.count(entries.length)}
            {multi && scope ? ` · ${scope === "user" ? LOGS.scopeUser : LOGS.scopeAll}` : ""}
          </span>
          <div className="logs-actions">
            <button
              type="button"
              className="tbtn"
              disabled={!entries.length}
              onClick={copyLogs}
            >
              {copied ? LOGS.copied : LOGS.copyAll}
            </button>
            {!confirmClear ? (
              <button
                type="button"
                className="tbtn danger"
                disabled={!entries.length || clearing}
                onClick={() => setConfirmClear(true)}
              >
                {LOGS.clear}
              </button>
            ) : (
              <>
                <button
                  type="button"
                  className="tbtn danger"
                  disabled={clearing}
                  onClick={() => void clear()}
                >
                  {LOGS.clearConfirm}
                </button>
                <button
                  type="button"
                  className="tbtn"
                  disabled={clearing}
                  onClick={() => setConfirmClear(false)}
                >
                  {LOGS.cancel}
                </button>
              </>
            )}
          </div>
        </div>
      </div>

      {problem && <div className="notice error" role="alert">{problem}</div>}
      {note && <p className="hint" role="status">{note}</p>}

      {loading && !entries.length ? (
        <p className="hint">{LOGS.loading}</p>
      ) : !entries.length ? (
        <p className="hint logs-empty">{filtered ? LOGS.emptyFiltered : LOGS.empty}</p>
      ) : (
        <ul className="logs-list" aria-label={SETTINGS.tabs.logs}>
          {entries.map((entry) => (
            <LogRow key={entry.id} entry={entry} />
          ))}
        </ul>
      )}

      {hasMore && oldestId !== undefined && (
        <div className="key-actions">
          <button
            type="button"
            className="tbtn"
            disabled={loadingMore}
            onClick={() => void load({ before: oldestId })}
          >
            {loadingMore ? LOGS.refreshing : LOGS.loadMore}
          </button>
        </div>
      )}
    </div>
  );
}

function LogRow({ entry }: { entry: AppLogEntry }) {
  const [copied, setCopied] = useState(false);
  const hasExtra = Boolean(entry.detail && Object.keys(entry.detail).length > 0) || Boolean(entry.request_id);
  const copyDetail = () => {
    try {
      navigator.clipboard.writeText(formatForCopy([entry])).then(() => {
        setCopied(true);
        setTimeout(() => setCopied(false), 1200);
      }, () => {});
    } catch { /* no clipboard */ }
  };
  return (
    <li className={`log-row level-${entry.level}`}>
      <div className="log-row-head">
        <span className={`log-level level-${entry.level}`}>{LOGS.badges[entry.level] ?? entry.level}</span>
        <span className="log-cat">{LOGS.categories[entry.category] ?? entry.category}</span>
        <span className="log-source">{entry.source}</span>
        <time className="log-time" dateTime={entry.created_at} title={formatFullTime(entry.created_at)}>
          {formatTime(entry.created_at)}
        </time>
      </div>
      <div className="log-msg">{entry.message}</div>
      {hasExtra && (
        <details className="log-details">
          <summary>{LOGS.details}</summary>
          <div className="log-detail-body">
            {entry.request_id && (
              <div className="log-req">
                <span>{LOGS.requestId}:</span> <code>{entry.request_id}</code>
              </div>
            )}
            {entry.detail && (
              <pre className="log-json">{JSON.stringify(entry.detail, null, 2)}</pre>
            )}
            <button type="button" className="tbtn log-copy-one" onClick={copyDetail}>
              {copied ? SETTINGS.copied : SETTINGS.copy}
            </button>
          </div>
        </details>
      )}
    </li>
  );
}
