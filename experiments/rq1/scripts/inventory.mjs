// Run from the repository root. Read only pinned Git trees.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { writeFileSync } from "node:fs";

const revisions = {
  W: "1a2b9d06a9065a1f7728083e84626fe9e8d40381",
  A: "2ef6988c69f346ccd6a1368ac3318f61a927ff40",
  B: "ecae2f27dc266e92a94ebb1691e37aa77eaafe84",
};
const historicalTarget = "b307de641d11f2bc4d8798b4f9fa2f37e89a2941";
const git = (...args) => execFileSync("git", args, { encoding: "utf8" });
const root = "frontend/src/";
const blobs = new Map();

function snapshot(revision) {
  const files = new Map();
  for (const entry of git("ls-tree", "-r", revision, "--", root)
    .trimEnd()
    .split("\n")) {
    const [metadata, file] = entry.split("\t");
    if (
      !/\.(ts|html|css)$/.test(file) ||
      /(?:\.spec|\.server|\.dev)\.ts$|\/server\.ts$/.test(file)
    )
      continue;
    const id = metadata.split(" ")[2];
    if (!blobs.has(id)) {
      const raw = git("cat-file", "blob", id);
      const lines =
        (raw.match(/\n/g)?.length ?? 0) +
        Number(raw.length > 0 && !raw.endsWith("\n"));
      const content = raw.replaceAll(/\r\n/g, "\n").trimEnd();
      const category = /@Component\(/.test(content)
        ? "component"
        : /@(?:Service|Injectable)\(/.test(content)
          ? "service"
          : "support";
      blobs.set(id, { lines, content, category });
    }
    files.set(file, blobs.get(id));
  }
  return { revision, files };
}

function inventory(source, destination) {
  const rows = Array.from(source.files, ([file, original]) => ({
    file: file.slice(root.length),
    category: original.category,
    unchanged: destination.files.get(file)?.content === original.content,
  }));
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

  const added = [...destination.files.keys()].filter(
    (file) => !source.files.has(file),
  );
  return {
    base: source.revision,
    target: destination.revision,
    summary,
    added,
    rows,
  };
}

function lineInventory(source, destination) {
  const changes = new Map();
  const diff = git(
    "diff",
    "--no-renames",
    "--no-ext-diff",
    "--no-textconv",
    "--diff-algorithm=myers",
    "--numstat",
    source.revision,
    destination.revision,
    "--",
    root,
  );
  for (const row of diff.trimEnd().split("\n")) {
    const [plus, minus, file] = row.split("\t");
    changes.set(file, [Number(plus), Number(minus)]);
  }
  const totals = { source: 0, target: 0, added: 0, deleted: 0, shared: 0 };
  const files = [];
  for (const file of new Set([
    ...source.files.keys(),
    ...destination.files.keys(),
  ])) {
    const before = source.files.get(file)?.lines ?? 0;
    const after = destination.files.get(file)?.lines ?? 0;
    const [added, deleted] = changes.get(file) ?? [0, 0];
    const shared = before - deleted;
    assert.equal(shared + added, after, file);
    const counts = { source: before, target: after, added, deleted, shared };
    for (const key of Object.keys(totals)) totals[key] += counts[key];
    files.push({ file: file.slice(root.length), ...counts });
  }
  return {
    ...totals,
    sourceRetainedPct: +((100 * totals.shared) / totals.source).toFixed(6),
    targetReusedPct: +((100 * totals.shared) / totals.target).toFixed(6),
    files,
  };
}

const W = snapshot(revisions.W);
const A = snapshot(revisions.A);
const B = snapshot(revisions.B);
// Preserve the original top-level inventory for existing readers.
const historical = inventory(W, snapshot(historicalTarget));
function compare(source, destination) {
  return {
    ...inventory(source, destination),
    lines: lineInventory(source, destination),
  };
}
const comparisons = { WA: compare(W, A), WB: compare(W, B), AB: compare(A, B) };
const formulas = {
  shared: "source - deleted = target - added",
  sourceRetainedPct: "100 * shared / source",
  targetReusedPct: "100 * shared / target",
};
writeFileSync(
  new URL("../results/inventory.json", import.meta.url),
  JSON.stringify({ ...historical, revisions, formulas, comparisons }, null, 2) +
    "\n",
);
console.table(
  Object.entries(comparisons).map(([pair, { summary, lines }]) => ({
    pair,
    filesPct: summary.all.percent,
    componentsPct: summary.component.percent,
    servicesPct: summary.service.percent,
    retainedPct: lines.sourceRetainedPct,
    reusedPct: lines.targetReusedPct,
  })),
);
