import { describe, expect, it, vi } from "vitest";

import { ApiClient } from "../api/client";
import { SessionSecretStore, type SecretStorageAdapter } from "../auth/secretStore";
import { SessionManager } from "../auth/sessionManager";

function memorySecrets(): SecretStorageAdapter {
  const values = new Map<string, string>();
  return {
    get: vi.fn(async (key) => values.get(key)),
    store: vi.fn(async (key, value) => {
      values.set(key, value);
    }),
    delete: vi.fn(async (key) => {
      values.delete(key);
    }),
  };
}

describe("SecretStorage session wrapper", () => {
  it("round-trips valid sessions and removes malformed values", async () => {
    const adapter = memorySecrets();
    const store = new SessionSecretStore(adapter);
    const session = { accessToken: "access", refreshToken: "refresh", expiresAt: 50_000 };
    await store.save(session);
    await expect(store.load()).resolves.toEqual(session);
    await adapter.store("yani.authentication.session", "not-json");
    await expect(store.load()).resolves.toBeUndefined();
    expect(adapter.delete).toHaveBeenCalled();
  });
});

describe("authentication state", () => {
  it("signs in, restores the session, and signs out without ordinary settings", async () => {
    const store = new SessionSecretStore(memorySecrets());
    const manager = new SessionManager(store, () => 1_000);
    const fetchImplementation = vi.fn(async (input: string | URL | Request) => {
      const url = String(input);
      if (url.endsWith("/auth/token")) {
        return Response.json({ access_token: "access", refresh_token: null, token_type: "bearer", expires_in: 60 });
      }
      return Response.json({ subject: "user-1", roles: [], permissions: [] });
    });
    const client = new ApiClient({
      baseUrl: () => "http://localhost/api/v1",
      tokenProvider: manager,
      fetchImplementation,
    });
    manager.setApiClient(client);
    await expect(manager.signIn("engineer@example.test", "safe-password")).resolves.toMatchObject({
      subject: "user-1",
    });
    expect(manager.state.status).toBe("signedIn");
    await expect(manager.restore()).resolves.toMatchObject({ status: "signedIn" });
    await manager.signOut();
    expect(manager.state.status).toBe("signedOut");
    await expect(manager.getAccessToken()).resolves.toBeUndefined();
  });

  it("moves an unauthorized session to the expired state", async () => {
    const manager = new SessionManager(new SessionSecretStore(memorySecrets()));
    await manager.clearSession();
    expect(manager.state.status).toBe("expired");
  });
});
