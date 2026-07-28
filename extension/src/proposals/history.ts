import type { ChangeRecord } from "../core/types";

const HISTORY_KEY = "yani.changeHistory";

export interface HistoryStorage {
  get<T>(key: string, defaultValue: T): T;
  update(key: string, value: unknown): Promise<void>;
}

export class ChangeHistory {
  public constructor(
    private readonly storage: HistoryStorage,
    private readonly limit = 20,
  ) {}

  public list(): ChangeRecord[] {
    const value = this.storage.get<unknown>(HISTORY_KEY, []);
    return Array.isArray(value) ? (value as ChangeRecord[]) : [];
  }

  public async add(record: ChangeRecord): Promise<void> {
    await this.storage.update(HISTORY_KEY, [record, ...this.list()].slice(0, this.limit));
  }

  public latest(): ChangeRecord | undefined {
    return this.list()[0];
  }

  public async remove(id: string): Promise<void> {
    await this.storage.update(
      HISTORY_KEY,
      this.list().filter((record) => record.id !== id),
    );
  }

  public async replace(record: ChangeRecord): Promise<void> {
    await this.storage.update(
      HISTORY_KEY,
      this.list().map((item) => (item.id === record.id ? record : item)),
    );
  }

  public clear(): Promise<void> {
    return this.storage.update(HISTORY_KEY, []);
  }
}
