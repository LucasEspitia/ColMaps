// Run from the repository root. Compare the working sources against the pre-Capacitor merge.
import { execFileSync } from "node:child_process";
import { readFileSync, writeFileSync, existsSync } from "node:fs";
const base = "1a2b9d06a9065a1f7728083e84626fe9e8d40381";
const git = (...args) =>
  execFileSync("git", args, { encoding: "utf8" }).trimEnd();
const root = "frontend/src/";
const files = git("ls-tree", "-r", "--name-only", base, "--", root)
  .split("\n")
  .filter(
    (f) =>
      /\.(ts|html|css)$/.test(f) &&
      !/(?:\.spec|\.server|\.dev)\.ts$|\/server\.ts$/.test(f),
  );
const normalize = (text) => text.replaceAll("\r\n", "\n").trimEnd();
const rows = files.map((file) => {
  const original = git("show", base + ":" + file);
  const current = existsSync(file) ? readFileSync(file, "utf8") : "";
  const category = /@Component\(/.test(original)
    ? "component"
    : /@(?:Service|Injectable)\(/.test(original)
      ? "service"
      : "support";
  return {
    file: file.slice(root.length),
    category,
    unchanged: normalize(current) === normalize(original),
  };
});
const summary = {};
for (const category of ["all", "component", "service"]) {
  const group = rows.filter(
    (r) => category === "all" || r.category === category,
  );
  const unchanged = group.filter(
    (r) =>
      r.unchanged &&
      (category !== "component" ||
        rows.every(
          (other) =>
            ![".html", ".css"].some(
              (ext) => other.file === r.file.slice(0, -3) + ext,
            ) || other.unchanged,
        )),
  ).length;
  summary[category] = {
    unchanged,
    baseline: group.length,
    percent: +((100 * unchanged) / group.length).toFixed(2),
  };
}
const added = git(
  "ls-files",
  "--cached",
  "--others",
  "--exclude-standard",
  "--",
  root,
)
  .split("\n")
  .filter(
    (f) =>
      /\.(ts|html|css)$/.test(f) &&
      !/(?:\.spec|\.server|\.dev)\.ts$|\/server\.ts$/.test(f) &&
      !files.includes(f),
  );
console.log(
  summary,
  added,
  rows.filter((r) => !r.unchanged),
);
writeFileSync(
  new URL("../results/inventory.json", import.meta.url),
  JSON.stringify({ base, summary, added, rows }, null, 2) + "\n",
);
