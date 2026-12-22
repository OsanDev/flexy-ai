import test from "node:test";
import assert from "node:assert/strict";
import { validateAndroidTestBackend } from "./validate-android-test-backend.mjs";

const acknowledgement = "isolated-non-production-backend";
const valid = {
  VITE_API_BASE_URL: "https://android-staging.example.test",
  FLEXY_ANDROID_TEST_BACKEND_ACK: acknowledgement,
};

test("accepts an HTTPS origin with explicit isolation acknowledgement", () => {
  assert.equal(validateAndroidTestBackend(valid), "https://android-staging.example.test");
});

test("rejects a missing backend URL", () => {
  assert.throws(
    () => validateAndroidTestBackend({ FLEXY_ANDROID_TEST_BACKEND_ACK: acknowledgement }),
    /VITE_TEST_API_BASE_URL is required/,
  );
});

test("rejects a malformed URL", () => {
  assert.throws(
    () => validateAndroidTestBackend({ ...valid, VITE_API_BASE_URL: "not-a-url" }),
    /valid absolute HTTPS URL/,
  );
});

test("rejects HTTP", () => {
  assert.throws(
    () => validateAndroidTestBackend({ ...valid, VITE_API_BASE_URL: "http://staging.example.test" }),
    /HTTPS origin only/,
  );
});

test("rejects URL paths, credentials, query strings, and fragments", () => {
  for (const value of [
    "https://user:pass@staging.example.test",
    "https://staging.example.test/api",
    "https://staging.example.test/?debug=1",
    "https://staging.example.test/#fragment",
  ]) {
    assert.throws(
      () => validateAndroidTestBackend({ ...valid, VITE_API_BASE_URL: value }),
      /HTTPS origin only/,
      value,
    );
  }
});

test("rejects the known production backend", () => {
  assert.throws(
    () => validateAndroidTestBackend({
      ...valid,
      VITE_API_BASE_URL: "https://flexy-ai-backend-production.up.railway.app",
    }),
    /known production Railway backend is blocked/,
  );
});

test("rejects a missing or incorrect isolation acknowledgement", () => {
  for (const value of [undefined, "", "yes", "isolated-production-backend"]) {
    assert.throws(
      () => validateAndroidTestBackend({ ...valid, FLEXY_ANDROID_TEST_BACKEND_ACK: value }),
      /exact value isolated-non-production-backend/,
    );
  }
});
