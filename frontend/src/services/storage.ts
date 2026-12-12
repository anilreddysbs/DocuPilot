import type { StoredDocumentRecord } from "../types/document";

const DB_NAME = "docupilot_db";
const DB_VERSION = 1;
const STORE_NAME = "documents";

function openDatabase(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === "undefined") {
      reject(new Error("IndexedDB is not available in this browser."));
      return;
    }
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        const store = db.createObjectStore(STORE_NAME, { keyPath: "documentId" });
        store.createIndex("updatedAt", "updatedAt", { unique: false });
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error ?? new Error("Failed to open IndexedDB."));
  });
}

export async function saveDocumentRecord(record: StoredDocumentRecord): Promise<void> {
  const db = await openDatabase();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readwrite");
    tx.objectStore(STORE_NAME).put(record);
    tx.oncomplete = () => {
      db.close();
      resolve();
    };
    tx.onerror = () => {
      db.close();
      reject(tx.error ?? new Error("Failed to save document locally."));
    };
  });
}

export async function listDocumentRecords(): Promise<StoredDocumentRecord[]> {
  if (typeof indexedDB === "undefined") {
    return [];
  }
  const db = await openDatabase();
  return new Promise<StoredDocumentRecord[]>((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readonly");
    const request = tx.objectStore(STORE_NAME).getAll();
    request.onsuccess = () => {
      const items = (request.result as StoredDocumentRecord[]) ?? [];
      items.sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
      db.close();
      resolve(items);
    };
    request.onerror = () => {
      db.close();
      reject(request.error ?? new Error("Failed to load local documents."));
    };
  });
}

export async function getDocumentRecord(documentId: string): Promise<StoredDocumentRecord | null> {
  const db = await openDatabase();
  return new Promise<StoredDocumentRecord | null>((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readonly");
    const request = tx.objectStore(STORE_NAME).get(documentId);
    request.onsuccess = () => {
      db.close();
      resolve((request.result as StoredDocumentRecord | undefined) ?? null);
    };
    request.onerror = () => {
      db.close();
      reject(request.error ?? new Error("Failed to read document."));
    };
  });
}

export async function deleteDocumentRecord(documentId: string): Promise<void> {
  const db = await openDatabase();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readwrite");
    tx.objectStore(STORE_NAME).delete(documentId);
    tx.oncomplete = () => {
      db.close();
      resolve();
    };
    tx.onerror = () => {
      db.close();
      reject(tx.error ?? new Error("Failed to delete document."));
    };
  });
}

export async function clearAllDocumentRecords(): Promise<void> {
  if (typeof indexedDB === "undefined") {
    return;
  }
  const db = await openDatabase();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readwrite");
    tx.objectStore(STORE_NAME).clear();
    tx.oncomplete = () => {
      db.close();
      resolve();
    };
    tx.onerror = () => {
      db.close();
      reject(tx.error ?? new Error("Failed to clear local documents."));
    };
  });
}

export async function estimateStorageUsage(): Promise<{ usedBytes: number; quotaBytes: number } | null> {
  if (typeof navigator !== "undefined" && navigator.storage?.estimate) {
    const est = await navigator.storage.estimate();
    return {
      usedBytes: est.usage ?? 0,
      quotaBytes: est.quota ?? 0,
    };
  }
  return null;
}
