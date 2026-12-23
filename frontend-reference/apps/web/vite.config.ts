import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // Capacitor's Android 9 emulator uses an older system WebView. Transpile
  // optional chaining, nullish coalescing, and other newer syntax so the
  // packaged app can execute on the supported Android baseline.
  build: {
    target: "es2015",
  },
});
