import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const outDir = mkdtempSync(join(tmpdir(), "watch-ts-"));
execFileSync("npx", ["tsc", "frontend/src/watch.ts", "--module", "nodenext",
  "--target", "es2022", "--moduleResolution", "nodenext", "--outDir", outDir],
  { stdio: "ignore" });
const { WatchMachine, parseVerdict } = await import(join(outDir, "watch.js"));

test("parseVerdict rejects bad JSON and empty positive", () => {
  assert.equal(parseVerdict("not json"), null);
  assert.equal(parseVerdict('{"state":"yes","summary":""}')?.state, "yes");
  assert.equal(parseVerdict('{"state":"maybe","summary":"x"}'), null);
});

test("fixture cases (ms)", () => {
  const cases = [
    { confirm: 2, cooldownSec: 60, samples: [[0, "yes"], [5000, "yes"], [10000, "yes"], [70000, "yes"]], expected: [5000] },
    { confirm: 2, cooldownSec: 0, samples: [[0, "yes"], [5000, "unknown"], [10000, "yes"], [15000, "yes"]], expected: [15000] },
    { confirm: 2, cooldownSec: 0, samples: [[0, "yes"], [5000, "unknown"], [10000, "yes"], [15000, "no"]], expected: [] },
    { confirm: 1, cooldownSec: 0, samples: [[0, "yes"], [5000, "unknown"], [10000, "yes"], [15000, "no"], [20000, "yes"]], expected: [0, 20000] },
    { confirm: 2, cooldownSec: 30, samples: [[0, "yes"], [5000, "yes"], [10000, "no"], [15000, "yes"], [20000, "yes"], [34000, "yes"], [35000, "yes"]], expected: [5000, 35000] },
    { confirm: 3, cooldownSec: 30, samples: [[0, "yes"], [5000, "yes"], [10000, "no"], [15000, "yes"], [20000, "yes"], [25000, "yes"]], expected: [25000] },
  ];
  for (const c of cases) {
    const machine = new WatchMachine({ prompt: "x", intervalSec: 5, confirm: c.confirm, cooldownSec: c.cooldownSec, severity: "info" });
    const fired = [];
    for (const [t, state] of c.samples) {
      if (machine.observe(state, t)) fired.push(t);
    }
    assert.deepEqual(fired, c.expected, JSON.stringify(c));
  }
});

process.on("exit", () => rmSync(outDir, { recursive: true, force: true }));