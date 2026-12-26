export function validateAndroidTestBackend(env = process.env) {
  const raw = env.VITE_API_BASE_URL?.trim();
  if (!raw) {
    throw new Error("No Android API origin is configured. VITE_TEST_API_BASE_URL is required. Configure a dedicated isolated test/staging backend URL in GitHub Actions repository variables; production fallback is intentionally disabled.");
  }

  let api;
  try {
    api = new URL(raw);
  } catch {
    throw new Error("VITE_API_BASE_URL must be a valid absolute HTTPS URL.");
  }

  if (
    api.protocol !== "https:" ||
    !api.hostname ||
    api.username ||
    api.password ||
    api.search ||
    api.hash ||
    (api.pathname !== "/" && api.pathname !== "")
  ) {
    throw new Error("VITE_API_BASE_URL must be an HTTPS origin only, without credentials, path, query, or fragment.");
  }

  if (api.hostname.toLowerCase() === "flexy-ai-backend-production.up.railway.app") {
    throw new Error("The known production Railway backend is blocked from Android verification builds. Configure a dedicated isolated test backend.");
  }

  if (env.FLEXY_ANDROID_TEST_BACKEND_ACK !== "isolated-non-production-backend") {
    throw new Error("Set FLEXY_ANDROID_TEST_BACKEND_ACK to the exact value isolated-non-production-backend only after confirming that VITE_TEST_API_BASE_URL points to an isolated non-production backend.");
  }

  return api.origin;
}

if (process.argv[1] && import.meta.url === new URL(`file://${process.argv[1]}`).href) {
  const origin = validateAndroidTestBackend();
  console.log("Isolated Android test API origin validated:", origin);
}
