import type { AccessTokenProvider, ApiClient } from "../api/client";
import { ApiError } from "../api/client";
import type { SessionProfile, StoredSession, TokenResponse } from "../core/types";
import type { SessionSecretStore } from "./secretStore";

export type AuthenticationState =
  | { status: "signedOut" }
  | { status: "restoring" }
  | { status: "signedIn"; profile: SessionProfile }
  | { status: "expired" };

export class SessionManager implements AccessTokenProvider {
  private session: StoredSession | undefined;
  private currentState: AuthenticationState = { status: "signedOut" };
  private readonly listeners = new Set<(state: AuthenticationState) => void>();
  private api: ApiClient | undefined;

  public constructor(
    private readonly secrets: SessionSecretStore,
    private readonly now: () => number = Date.now,
  ) {}

  public setApiClient(api: ApiClient): void {
    this.api = api;
  }

  public get state(): AuthenticationState {
    return this.currentState;
  }

  public onDidChange(listener: (state: AuthenticationState) => void): { dispose(): void } {
    this.listeners.add(listener);
    return { dispose: () => this.listeners.delete(listener) };
  }

  public async restore(): Promise<AuthenticationState> {
    this.setState({ status: "restoring" });
    this.session = await this.secrets.load();
    if (this.session === undefined) {
      this.setState({ status: "signedOut" });
      return this.currentState;
    }
    try {
      await this.ensureFresh();
      const profile = await this.requireApi().getSession();
      this.setState({ status: "signedIn", profile });
    } catch {
      await this.expire();
    }
    return this.currentState;
  }

  public async signIn(email: string, password: string, signal?: AbortSignal): Promise<SessionProfile> {
    const token = await this.requireApi().signIn(email, password, signal);
    await this.storeToken(token);
    const profile = await this.requireApi().getSession(signal);
    this.setState({ status: "signedIn", profile });
    return profile;
  }

  public async signOut(): Promise<void> {
    this.session = undefined;
    await this.secrets.clear();
    this.setState({ status: "signedOut" });
  }

  public async getAccessToken(): Promise<string | undefined> {
    if (this.session === undefined) {
      this.session = await this.secrets.load();
    }
    if (this.session === undefined) {
      return undefined;
    }
    try {
      await this.ensureFresh();
      return this.session?.accessToken;
    } catch {
      await this.expire();
      return undefined;
    }
  }

  public async clearSession(): Promise<void> {
    this.session = undefined;
    await this.secrets.clear();
    this.setState({ status: "expired" });
  }

  private async ensureFresh(): Promise<void> {
    if (this.session === undefined || this.session.expiresAt > this.now() + 30_000) {
      return;
    }
    if (this.session.refreshToken === undefined) {
      throw new ApiError("The session has expired", 401, "session_expired");
    }
    const token = await this.requireApi().refresh(this.session.refreshToken);
    await this.storeToken(token);
  }

  private async storeToken(token: TokenResponse): Promise<void> {
    this.session = {
      accessToken: token.access_token,
      ...(token.refresh_token === null ? {} : { refreshToken: token.refresh_token }),
      expiresAt: this.now() + token.expires_in * 1000,
    };
    await this.secrets.save(this.session);
  }

  private async expire(): Promise<void> {
    await this.clearSession();
  }

  private requireApi(): ApiClient {
    if (this.api === undefined) {
      throw new Error("SessionManager requires an API client before use");
    }
    return this.api;
  }

  private setState(state: AuthenticationState): void {
    this.currentState = state;
    for (const listener of this.listeners) {
      listener(state);
    }
  }
}
