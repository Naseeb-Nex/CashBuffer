import { test } from "node:test";
import * as assert from "node:assert";
import { getAuthMode } from "./auth-mode.ts";

test("auth-mode returns correct mode from env", () => {
    process.env.NEXT_PUBLIC_AUTH_MODE = "local";
    assert.strictEqual(getAuthMode(), "local");
    process.env.NEXT_PUBLIC_AUTH_MODE = "kinde";
    assert.strictEqual(getAuthMode(), "kinde");
});
