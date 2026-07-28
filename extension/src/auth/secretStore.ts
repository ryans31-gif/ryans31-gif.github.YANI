import type { StoredSession } from "../core/types";

const SESSION_KEY = "yani.authentication.session";

export interface SecretStorageAdapter {
  get(key: string): Promise<string | undefined>;
  store(key: string, value: string): Promise<void>;
  delete(key: string): Promise<void>;
}

export class SessionSecretStore {
  public constructor(private readonly storage: SecretStorageAdapter) {}

  public async load(): Promise<StoredSession | undefined> {
    const value = await this.storage.get(SESSION_KEY);
    if (value === undefined) {
      return undefined;
    }
    try {
      const parsed: unknown = JSON.parse(value);
      if (!isStoredSession(parsed)) {
        await this.clear();
        return undefined;
      }
      return parsed;
    } catch {
      await this.clear();
      return undefined;
    }
  }

  public save(session: StoredSession): Promise<void> {
    return this.storage.store(SESSION_KEY, JSON.stringify(session));
  }

  public clear(): Promise<void> {
    return this.storage.delete(SESSION_KEY);
  }
}

function isStoredSession(value: unknown): value is StoredSession {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    return false;
  }
  const candidate = value as Readonly<Record<string, unknown>>;
  return (
    typeof candidate.accessToken === "string" &&
    candidate.accessToken.length > 0 &&
    typeof candidate.expiresAt === "number" &&
    (candidate.refreshToken === undefined || typeof candidate.refreshToken === "string")
  );
}
