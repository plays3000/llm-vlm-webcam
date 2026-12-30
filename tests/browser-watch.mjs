import assert from 'node:assert/strict';

// Minimal reproduction of backend parseCheckAnswer
function parseCheckAnswer(raw) {
  if (typeof raw !== 'string' || !raw.trim()) {
    return { verdict: { state: 'unknown', summary: '판정 형식 오류' }, invalid: true };
  }
  try {
    const data = JSON.parse(raw.trim().replace(/^```(?:json)?\s*|\s*```\s*$/g, ""));
    if (
      data &&
      typeof data === 'object' &&
      ['yes','no','unknown'].includes(data.state) &&
      typeof data.summary === 'string' &&
      data.summary.trim() &&
      data.summary.replace(/[\x00-\x1f]/g, "").length <= 180
    ) {
      return {
        verdict: {
          state: data.state,
          summary: data.summary.replace(/[\x00-\x1f]/g, ' ').slice(0,180),
        },
        invalid: false,
      };
    }
  } catch {}
  return { verdict: { state: 'unknown', summary: '판정 형식 오류' }, invalid: true };
}

// WatchMachine minimal
class WatchMachine {
  hits = 0;
  active = false;
  lastFiredAt = null;
  constructor(rule) { this.rule = rule; }
  observe(state, now) {
    if (state === 'yes') this.hits++;
    else if (state === 'no') { this.hits = 0; this.active = false; }
    else { this.hits = 0; return false; }
    if (this.hits < this.rule.confirm || this.active) return false;
    if (this.lastFiredAt !== null && now - this.lastFiredAt < this.rule.cooldownSec * 1000) return false;
    this.lastFiredAt = now;
    this.active = true;
    return true;
  }
}

// Test 1: invalid JSON should be marked invalid
const bad = parseCheckAnswer('not json');
assert.equal(bad.invalid, true, 'invalid JSON must be flagged invalid');
assert.equal(bad.verdict.state, 'unknown', 'invalid verdict state must be unknown');

// Test 2: invalid JSON must not fire event
const machine = new WatchMachine({ confirm: 2, cooldownSec: 60 });
machine.observe('yes', 0);
const fired = machine.observe(bad.verdict.state, 1000); // unknown resets hits
assert.equal(fired, false, 'unknown verdict must not fire event');
assert.equal(machine.hits, 0, 'hits must reset on unknown');

// Test 3: empty key omission simulation
function buildApiBody(auth, op, fields) {
  const body = {
    url: auth.url,
    ...(auth.key ? { key: auth.key } : {}),
    op,
    ...fields,
  };
  return body;
}
const bodyEmpty = buildApiBody({ url: 'http://x', key: '' }, 'models', {});
assert.equal('key' in bodyEmpty, false, 'empty key must be omitted');
const bodyWithKey = buildApiBody({ url: 'http://x', key: 'abc' }, 'models', {});
assert.equal(bodyWithKey.key, 'abc', 'non-empty key must be sent');

console.log('browser-watch test passed: invalid JSON does not fire, empty key omitted');