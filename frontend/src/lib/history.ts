import type { AnalysisResult } from "../api";

const DB_NAME = "nutrilens";
const DB_VERSION = 1;
const STORE = "history";

/** History retention: records older than this are removed automatically. */
export const RETAIN_DAYS = 3;
/** Maximum number of saved analyses; the oldest are removed first beyond this. */
export const MAX_ENTRIES = 15;

const DAY_MS = 24 * 60 * 60 * 1000;
const RETAIN_MS = RETAIN_DAYS * DAY_MS;

/** A saved analysis: the immutable original plus the current (possibly edited) values. */
export type HistoryEntry = {
  id: string;
  createdAt: number;
  updatedAt: number;
  original: AnalysisResult;
  current: AnalysisResult;
  /** Data URL of the analyzed photo, so cards render without re-analysis. */
  image: string | null;
};

/** Loose check for a stored analysis payload (mirrors the session-storage guard). */
function asResult(value: unknown): AnalysisResult | null {
  if (typeof value !== "object" || value === null) return null;
  const candidate = value as Partial<AnalysisResult>;
  if (typeof candidate.filename !== "string" || !Array.isArray(candidate.dishes)) return null;
  return candidate as AnalysisResult;
}

/** Coerce a stored timestamp (ms number, ISO string, or Date) into a millisecond number. */
function toTimestamp(value: unknown): number | null {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (value instanceof Date) {
    const ms = value.getTime();
    return Number.isNaN(ms) ? null : ms;
  }
  if (typeof value === "string") {
    const ms = Date.parse(value);
    return Number.isNaN(ms) ? null : ms;
  }
  return null;
}

/**
 * Normalize a stored record into a `HistoryEntry`.
 *
 * Records written by earlier builds could store a single analysis payload (`result`,
 * `analysis`, or `data`) instead of the `original`/`current` pair, or a string/Date timestamp.
 * They are still valid history, so they are upgraded on read instead of being dropped. Returns
 * null only when the record has no usable id or analysis payload.
 */
export function normalizeEntry(value: unknown): HistoryEntry | null {
  if (typeof value !== "object" || value === null) return null;
  const raw = value as Record<string, unknown>;
  if (typeof raw.id !== "string" || raw.id.length === 0) return null;

  const legacy = asResult(raw.result) ?? asResult(raw.analysis) ?? asResult(raw.data);
  const original = asResult(raw.original) ?? asResult(raw.current) ?? legacy;
  if (original === null) return null;

  const createdAt = toTimestamp(raw.createdAt) ?? 0;
  return {
    id: raw.id,
    createdAt,
    updatedAt: toTimestamp(raw.updatedAt) ?? createdAt,
    original,
    current: asResult(raw.current) ?? legacy ?? original,
    image: typeof raw.image === "string" ? raw.image : null,
  };
}

function newId(): string {
  const globalCrypto = globalThis.crypto as { randomUUID?: () => string } | undefined;
  if (globalCrypto?.randomUUID) return globalCrypto.randomUUID();
  return `h_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 10)}`;
}

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === "undefined") {
      reject(new Error("IndexedDB is not available in this browser."));
      return;
    }
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(STORE)) {
        const store = db.createObjectStore(STORE, { keyPath: "id" });
        store.createIndex("createdAt", "createdAt");
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error ?? new Error("Failed to open IndexedDB."));
  });
}

function toPromise<T>(request: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error ?? new Error("IndexedDB request failed."));
  });
}

/** Save a new analysis and return the created entry, or null if storage failed. */
export async function addHistoryEntry(input: {
  original: AnalysisResult;
  current: AnalysisResult;
  image: string | null;
}): Promise<HistoryEntry | null> {
  try {
    // Enforce retention before writing so a new analysis can never exceed the limits.
    await cleanupHistory();
    const db = await openDb();
    try {
      const now = Date.now();
      const entry: HistoryEntry = {
        id: newId(),
        createdAt: now,
        updatedAt: now,
        original: input.original,
        current: input.current,
        image: input.image,
      };
      const tx = db.transaction(STORE, "readwrite");
      await toPromise(tx.objectStore(STORE).add(entry));
      return entry;
    } finally {
      db.close();
    }
  } catch {
    return null;
  }
}

/** Read one entry by id. Throws on storage failure; resolves null when not found. */
export async function getHistoryEntry(id: string): Promise<HistoryEntry | null> {
  const db = await openDb();
  try {
    const tx = db.transaction(STORE, "readonly");
    const result = await toPromise(tx.objectStore(STORE).get(id) as IDBRequest<unknown>);
    return normalizeEntry(result);
  } finally {
    db.close();
  }
}

/** List all entries, newest first. Throws on storage failure so the page can show an error. */
export async function listHistoryEntries(): Promise<HistoryEntry[]> {
  const db = await openDb();
  try {
    const tx = db.transaction(STORE, "readonly");
    const all = await toPromise(tx.objectStore(STORE).getAll() as IDBRequest<unknown[]>);
    return all
      .map(normalizeEntry)
      .filter((entry): entry is HistoryEntry => entry !== null)
      .sort((a, b) => b.createdAt - a.createdAt);
  } finally {
    db.close();
  }
}

/** Update the current values of an entry (e.g. after an edit). Best-effort. */
export async function updateHistoryEntry(
  id: string,
  patch: Partial<Pick<HistoryEntry, "current" | "updatedAt">>,
): Promise<boolean> {
  try {
    const db = await openDb();
    try {
      const tx = db.transaction(STORE, "readwrite");
      const store = tx.objectStore(STORE);
      const existing = await toPromise(store.get(id) as IDBRequest<unknown>);
      const base = normalizeEntry(existing);
      if (base === null) return false;
      await toPromise(store.put({ ...base, ...patch }));
      return true;
    } finally {
      db.close();
    }
  } catch {
    return false;
  }
}

/** Delete one entry. Best-effort. */
export async function deleteHistoryEntry(id: string): Promise<void> {
  try {
    const db = await openDb();
    try {
      const tx = db.transaction(STORE, "readwrite");
      await toPromise(tx.objectStore(STORE).delete(id));
    } finally {
      db.close();
    }
  } catch {
    /* storage unavailable */
  }
}

/** Delete every entry. Best-effort. */
export async function clearHistory(): Promise<void> {
  try {
    const db = await openDb();
    try {
      const tx = db.transaction(STORE, "readwrite");
      await toPromise(tx.objectStore(STORE).clear());
    } finally {
      db.close();
    }
  } catch {
    /* storage unavailable */
  }
}

/**
 * Enforce retention limits: delete entries older than `RETAIN_DAYS`, then trim the oldest
 * entries until at most `MAX_ENTRIES` remain. An entry's photo is stored inside the record, so
 * deleting the record also removes its image. Records whose stored timestamp cannot be read are
 * never deleted (we must not destroy history we cannot date). Best-effort — failures are ignored.
 */
export async function cleanupHistory(now: number = Date.now()): Promise<void> {
  try {
    const db = await openDb();
    try {
      const tx = db.transaction(STORE, "readwrite");
      const store = tx.objectStore(STORE);
      const stored = await toPromise(store.getAll() as IDBRequest<unknown[]>);

      const cutoff = now - RETAIN_MS;
      const dated: { id: string; createdAt: number }[] = [];
      for (const value of stored) {
        const entry = normalizeEntry(value);
        const createdAt =
          typeof value === "object" && value !== null
            ? toTimestamp((value as Record<string, unknown>).createdAt)
            : null;
        if (entry !== null && createdAt !== null) dated.push({ id: entry.id, createdAt });
      }

      const oldestFirst = [...dated].sort((a, b) => a.createdAt - b.createdAt);
      const expired = oldestFirst.filter((item) => item.createdAt < cutoff);
      const fresh = oldestFirst.filter((item) => item.createdAt >= cutoff);
      const overflow = Math.max(0, fresh.length - MAX_ENTRIES);
      const trimmed = fresh.slice(0, overflow);

      for (const item of [...expired, ...trimmed]) {
        await toPromise(store.delete(item.id));
      }
    } finally {
      db.close();
    }
  } catch {
    /* storage unavailable — cleanup is best-effort */
  }
}

export type HistoryGroup = { key: string; label: string; entries: HistoryEntry[] };

/** True when the current values differ from the original analysis (i.e. the user edited it). */
export function isEditedEntry(entry: HistoryEntry): boolean {
  return JSON.stringify(entry.current) !== JSON.stringify(entry.original);
}

function startOfDay(timestamp: number): number {
  const date = new Date(timestamp);
  date.setHours(0, 0, 0, 0);
  return date.getTime();
}

/** Group entries into Today, Yesterday, Previous 7 days, and Older (local time). */
export function groupHistory(entries: HistoryEntry[], now: number = Date.now()): HistoryGroup[] {
  const today = startOfDay(now);
  const yesterday = today - DAY_MS;
  const weekAgo = today - 7 * DAY_MS;

  const buckets: Record<string, HistoryEntry[]> = {
    today: [],
    yesterday: [],
    previous7: [],
    older: [],
  };

  for (const entry of entries) {
    const day = startOfDay(entry.createdAt);
    if (day >= today) buckets.today.push(entry);
    else if (day === yesterday) buckets.yesterday.push(entry);
    else if (day >= weekAgo) buckets.previous7.push(entry);
    else buckets.older.push(entry);
  }

  return [
    { key: "today", label: "Today", entries: buckets.today },
    { key: "yesterday", label: "Yesterday", entries: buckets.yesterday },
    { key: "previous7", label: "Previous 7 days", entries: buckets.previous7 },
    { key: "older", label: "Older", entries: buckets.older },
  ].filter((group) => group.entries.length > 0);
}
