import { readFileSync } from "node:fs";

const app = readFileSync(new URL("../src/App.tsx", import.meta.url), "utf8");
const forbidden = [
  "VIDEO WORKFLOW TEST ENVIRONMENT",
  "DEVELOPMENT HARNESS",
  "NOT A PRODUCTION EDITOR",
];
const missing = forbidden.filter((marker) => app.includes(marker));
if (missing.length) {
  console.error("Production editor shell contains development-only copy:", missing.join(", "));
  process.exit(1);
}
const required = [
  "ProjectDashboard",
  "AssetLibrary",
  "TimelineComposer",
  "ExportPanel",
];
const absent = required.filter((name) => !app.includes(name));
if (absent.length) {
  console.error("Production editor shell is missing required workspace integrations:", absent.join(", "));
  process.exit(1);
}
console.log("Production editor shell check passed.");
