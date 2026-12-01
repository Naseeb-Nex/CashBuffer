import test, { mock } from "node:test";
import assert from "node:assert/strict";

let mockIsAuthenticated = async () => true;
let mockGetUser = async () => ({ id: "user-123", email: "test@example.com", given_name: "Test", family_name: "User", picture: null });
let mockGetAccessTokenRaw = async () => "access-token-123";
let mockGetIdTokenRaw = async () => "id-token-123";

mock.module("@kinde-oss/kinde-auth-nextjs/server", {
  namedExports: {
    getKindeServerSession: () => ({
      isAuthenticated: mockIsAuthenticated,
      getUser: mockGetUser,
      getAccessTokenRaw: mockGetAccessTokenRaw,
      getIdTokenRaw: mockGetIdTokenRaw,
    }),
  },
});

const { getAuthenticatedUser } = await import("./session.ts");

test("getAuthenticatedUser: uses access token when available", async () => {
  mockIsAuthenticated = async () => true;
  mockGetUser = async () => ({ id: "user-123", email: "test@example.com", given_name: "Test", family_name: "User", picture: null });
  mockGetAccessTokenRaw = async () => "access-token-abc";
  mockGetIdTokenRaw = async () => "id-token-xyz";

  let capturedUrl = "";
  let capturedHeaders: Record<string, string> = {};
  let capturedBody = "";

  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    capturedUrl = input.toString();
    capturedHeaders = (init?.headers || {}) as Record<string, string>;
    capturedBody = (init?.body || "") as string;
    return new Response(JSON.stringify({ status: "success", user: { id: "db-1", idp_user_id: "user-123", email: "test@example.com", telegram_chat_id: null, created_at: new Date(), updated_at: new Date() } }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  };

  try {
    const session = await getAuthenticatedUser();
    assert.equal(session.isAuthenticated, true);
    assert.equal(session.dbUser?.idp_user_id, "user-123");
    assert.ok(capturedUrl.includes("/auth/sync"));
    assert.equal(capturedHeaders["Authorization"], "Bearer access-token-abc");
    const bodyObj = JSON.parse(capturedBody);
    assert.equal(bodyObj.idp_user_id, "user-123");
    assert.equal(bodyObj.email, "test@example.com");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("getAuthenticatedUser: falls back to id token when access token is missing", async () => {
  mockIsAuthenticated = async () => true;
  mockGetUser = async () => ({ id: "user-123", email: "test@example.com", given_name: "Test", family_name: "User", picture: null });
  mockGetAccessTokenRaw = async () => undefined as unknown as string;
  mockGetIdTokenRaw = async () => "id-token-xyz";

  let capturedHeaders: Record<string, string> = {};
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    capturedHeaders = (init?.headers || {}) as Record<string, string>;
    return new Response(JSON.stringify({ status: "success", user: { id: "db-1", idp_user_id: "user-123", email: "test@example.com", telegram_chat_id: null, created_at: new Date(), updated_at: new Date() } }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  };

  try {
    const session = await getAuthenticatedUser();
    assert.equal(session.isAuthenticated, true);
    assert.equal(capturedHeaders["Authorization"], "Bearer id-token-xyz");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("getAuthenticatedUser: falls back to user id when both tokens are missing", async () => {
  mockIsAuthenticated = async () => true;
  mockGetUser = async () => ({ id: "user-123", email: "test@example.com", given_name: "Test", family_name: "User", picture: null });
  mockGetAccessTokenRaw = async () => undefined as unknown as string;
  mockGetIdTokenRaw = async () => undefined as unknown as string;

  let capturedHeaders: Record<string, string> = {};
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    capturedHeaders = (init?.headers || {}) as Record<string, string>;
    return new Response(JSON.stringify({ status: "success", user: { id: "db-1", idp_user_id: "user-123", email: "test@example.com", telegram_chat_id: null, created_at: new Date(), updated_at: new Date() } }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  };

  try {
    const session = await getAuthenticatedUser();
    assert.equal(session.isAuthenticated, true);
    assert.equal(capturedHeaders["Authorization"], "Bearer user-123");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("getAuthenticatedUser: handles backend error path gracefully", async () => {
  mockIsAuthenticated = async () => true;
  mockGetUser = async () => ({ id: "user-123", email: "test@example.com", given_name: "Test", family_name: "User", picture: null });
  mockGetAccessTokenRaw = async () => "access-token-123";

  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => {
    return new Response(JSON.stringify({ detail: "Internal Server Error" }), {
      status: 500,
      headers: { "Content-Type": "application/json" },
    });
  };

  try {
    const session = await getAuthenticatedUser();
    assert.equal(session.isAuthenticated, false);
    assert.equal(session.dbUser, null);
  } finally {
    globalThis.fetch = originalFetch;
  }
});
