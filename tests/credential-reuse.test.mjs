import assert from "node:assert/strict";
import test from "node:test";
import { credentialChoices, connectionCard } from "../web/tool-connections.js";

const esc = (s) => s.replaceAll("<", "&lt;").replaceAll('"', "&quot;");
const source = {
  id: "service/clock",
  label: "<button>Clock</button>",
  revision: "opaque-source-revision",
};
const connection = {
  name: "forecast",
  title: "Forecast",
  method: "GET",
  url: "https://data.example.org/v1/week",
  fields: [{ header: "X-Key", scheme: "raw" }],
};

test("only server-supplied choices are offered, with manual entry available", () => {
  const manual = credentialChoices(connection, false, esc);
  assert.doesNotMatch(manual, /select/);
  assert.match(manual, /type="password"/);

  const one = credentialChoices(
    { ...connection, credential_sources: [source] },
    false,
    esc,
  );
  assert.match(one, /value="service\/clock"/);
  assert.match(one, /value="manual"/);
  assert.doesNotMatch(one, /opaque-source-revision|<button>|password/);

  const other = { ...source, id: "tool/time" };
  const two = credentialChoices(
    { ...connection, credential_sources: [source, other] },
    false,
    esc,
  );
  assert.match(two, /value="" disabled selected/);
  assert.match(two, /value="tool\/time"/);
});

test("linked credentials are identified on the card and in revocation", () => {
  const linked = {
    ...connection,
    credential_source: source,
    connected: true,
  };
  const card = connectionCard(linked, {
    esc,
    btn: (_label, cmd) => cmd,
    ic: () => "",
  });
  assert.match(card, /tool-revoke:forecast/);
  assert.match(card, /tool-connect:forecast/);
  assert.match(card, /service\/clock/);
  assert.doesNotMatch(card, /<button>|opaque-source-revision/);
  const replace = credentialChoices(
    { ...linked, credential_sources: [source] },
    false,
    esc,
  );
  assert.doesNotMatch(replace, /select/);
  assert.match(replace, /type="password"/);
  const revoke = credentialChoices(linked, true, esc);
  assert.match(revoke, /original connection will stay active/);
  assert.doesNotMatch(revoke, /input|select/);
});

test("both replacing and revoking a source warn about affected tools", () => {
  const primary = { ...connection, dependents: ["time", "<script>"] };
  for (const revoke of [false, true]) {
    const notice = credentialChoices(primary, revoke, esc);
    assert.match(notice, /fresh approval/);
    assert.match(notice, /<code>time<\/code>/);
    assert.doesNotMatch(notice, /<script>/);
  }
});
