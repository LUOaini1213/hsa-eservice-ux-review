// Walks every answer set a user of the prototype can produce (the same questions, options and
// "at least one answer" rule as docs/app.js) and requires a result for each of them.
// Kept out of tests/rules.test.mjs because tests/mutate.mjs runs that file once per mutant.
import test from "node:test";
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";

const target = process.env.RULES_MODULE ? pathToFileURL(process.env.RULES_MODULE).href : new URL("../docs/rules.js", import.meta.url).href;
const R = await import(target);

function* choices(q, answers) {
  const opts = R.optionsFor(q, answers);
  if (q.type === "radio") { yield* opts.map((o) => o.value); return; }
  const free = opts.filter((o) => !o.exclusive).map((o) => o.value);
  for (let mask = 1; mask < 1 << free.length; mask++) yield free.filter((_, k) => (mask >> k) & 1);
  for (const o of opts) if (o.exclusive) yield [o.value];
}

function* walk(answers = {}, step = 0) {
  const q = R.visibleQuestions(answers)[step];
  if (!q) { yield answers; return; }
  for (const v of choices(q, answers)) yield* walk({ ...answers, [q.id]: v }, step + 1);
}

test("every reachable answer set gives a complete result and never throws", () => {
  const kinds = new Set(["registration", "notification", "retail-only", "sar-reexport", "unknown"]);
  const failures = [];
  let n = 0;
  for (const a of walk()) {
    n += 1;
    try {
      const r = R.assess(a);
      assert.ok(kinds.has(r.product.kind));
      if (r.product.kind === "registration") assert.ok(r.product.recommended && r.product.documents.length > 0);
      else assert.ok(r.product.text.length > 20);
      assert.ok(r.nextSteps.length > 0);
      assert.ok(Number.isFinite(R.indicativeFees(r)));
      assert.ok(!/undefined|NaN/.test(R.resultText(r)));
    } catch (e) {
      failures.push(`${JSON.stringify(a)}: ${e.message}`);
    }
  }
  assert.equal(n, 100550, "size of the grid; update it when a question or option changes");
  assert.deepEqual(failures.slice(0, 5), [], `${failures.length} of ${n} answer sets fail`);
});
