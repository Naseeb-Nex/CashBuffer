import { getKindeServerSession } from "@kinde-oss/kinde-auth-nextjs/server";
import { HttpClient } from "../http-client.ts";

export interface SyncedUser {
  id: string;
  idp_user_id: string;
  email: string | null;
  telegram_chat_id: string | null;
  created_at: string | Date;
  updated_at: string | Date;
}

export interface AuthenticatedSession {
  isAuthenticated: boolean;
  kindeUser: {
    id: string;
    email: string | null;
    given_name: string | null;
    family_name: string | null;
    picture: string | null;
  } | null;
  dbUser: SyncedUser | null;
}

/**
 * Server session helper: checks Kinde authentication,
 * retrieves Kinde user, and synchronizes with FastAPI backend users table.
 */
export async function getAuthenticatedUser(): Promise<AuthenticatedSession> {
  try {
    const { isAuthenticated, getUser, getAccessTokenRaw, getIdTokenRaw } = getKindeServerSession();
    const authed = await isAuthenticated();
    if (!authed) {
      return { isAuthenticated: false, kindeUser: null, dbUser: null };
    }

    const kindeUser = await getUser();
    if (!kindeUser || !kindeUser.id) {
      return { isAuthenticated: false, kindeUser: null, dbUser: null };
    }

    // Attempt to obtain raw bearer token for backend auth (prefer access token with audience)
    let bearerToken: string | undefined;
    try {
      if (typeof getAccessTokenRaw === "function") {
        bearerToken = (await getAccessTokenRaw()) || undefined;
      }
      if (!bearerToken && typeof getIdTokenRaw === "function") {
        bearerToken = (await getIdTokenRaw()) || undefined;
      }
    } catch {
      // Ignore token retrieval errors and fall back to user.id
    }

    if (!bearerToken) {
      bearerToken = kindeUser.id;
    }

    const client = new HttpClient();
    const res = await client.request<{ status: string; user: SyncedUser }>("/auth/sync", {
      method: "POST",
      token: bearerToken,
      body: JSON.stringify({
        idp_user_id: kindeUser.id,
        email: kindeUser.email || null,
      }),
    });

    return {
      isAuthenticated: true,
      kindeUser,
      dbUser: res.user,
    };
  } catch (err) {
    console.error("Error retrieving authenticated session:", err);
    return { isAuthenticated: false, kindeUser: null, dbUser: null };
  }
}
