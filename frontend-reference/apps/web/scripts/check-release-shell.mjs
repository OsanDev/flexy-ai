import { readdir, readFile } from "node:fs/promises";
import { join, relative } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../dist/", import.meta.url));
const forbidden = [
  ["DEVELOPMENT HARNESS", /DEVELOPMENT\s+HARNESS/i],
  ["NOT A PRODUCTION EDITOR", /NOT A PRODUCTION EDITOR/i],
  ["VIDEO WORKFLOW TEST ENVIRONMENT", /VIDEO WORKFLOW TEST ENVIRONMENT/i],
  ["browser integration lab", /browser integration lab/i],
];

async function walk(directory) {
  const entries = await readdir(directory, { withFileTypes: true });
  const files = [];
  for (const entry of entries) {
    const path = join(directory, entry.name);
    if (entry.isDirectory()) files.push(...await walk(path));
    else if (/\.(html|js|css|json|webmanifest)$/i.test(entry.name)) files.push(path);
  }
  return files;
}

let files;
try {
  files = await walk(root);
} catch (error) {
  console.error("Release-shell check could not read the Vite dist directory:", error);
  process.exit(1);
}
if (files.length === 0) {
  console.error("Release-shell check found no production assets in dist.");
  process.exit(1);
}

const violations = [];
for (const file of files) {
  const content = await readFile(file, "utf8");
  for (const [label, pattern] of forbidden) {
    if (pattern.test(content)) violations.push(`${label} found in ${relative(root, file)}`);
  }
}
if (violations.length) {
  console.error("Release-shell check failed:");
  for (const violation of violations) console.error(`- ${violation}`);
  process.exit(1);
}
console.log(`Release-shell check passed: scanned ${files.length} production assets; no development-harness markers found.`);
