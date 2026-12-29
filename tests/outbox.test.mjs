import assert from "node:assert/strict";
import test from "node:test";
import { Outbox } from "../web/outbox.js";

const event = (id, agent = "root", text = "hello") => ({
  id,
  agent,
  text,
  kind: "feedback",
});

test("a receipt keeps the local bubble visible until history catches up", () => {
  const box = new Outbox();
  const past = [event(3)];
  const message = box.add("root", "hello", past);
  assert.deepEqual(box.visible(past), [message]);
  message.id = 5;
  assert.deepEqual(box.visible([event(4, "other"), ...past]), [message]);
  assert.deepEqual(box.visible([event(5), ...past]), []);
  assert.deepEqual(box.visible([]), []);
});

test("a poll before the receipt does not hide a second identical send", () => {
  const box = new Outbox();
  const one = box.add("root", "hello", []);
  const two = box.add("root", "hello", []);
  const other = box.add("other", "hello", []);
  const early = [event(6), { ...event(5), kind: "answer" }];
  assert.deepEqual(box.visible(early), [two, other]);
  two.id = 6; // Responses can arrive in the opposite order.
  assert.deepEqual(box.visible(early), [one, other]);
  assert.deepEqual(box.visible(early), [one, other]);
  one.id = 7;
  assert.deepEqual(box.visible([event(7), ...early]), [other]);
});

test("an unconfirmed delivery can be edited or reconciled, never automatically retried", () => {
  const box = new Outbox();
  const failed = box.add("root", "hello", [event(1)]);
  assert.equal(box.edit(failed.key), undefined);
  failed.delivery = "unconfirmed";
  assert.deepEqual(box.visible([event(2, "other"), event(1)]), [failed]);
  assert.equal(box.edit(failed.key).text, "hello");
  assert.deepEqual(box.visible([]), []);
  const late = box.add("root", "hello", []);
  late.delivery = "unconfirmed";
  const next = box.add("root", "hello", []);
  assert.deepEqual(box.visible([event(3)]), [next]);
  assert.deepEqual(box.visible([event(3)]), [next]);
});

test("receipts outside the latest 120 events do not reappear as new messages", () => {
  const box = new Outbox();
  const message = box.add("root", "hello", []);
  message.id = 12;
  assert.deepEqual(box.visible([event(180, "other")]), []);
});

test("image posts with the same caption reconcile only by their own client ID", () => {
  const box = new Outbox();
  const plain = box.add("root", "hello", []);
  const first = box.add("root", "hello", [], { client_id: "one", files: [{}] });
  const second = box.add("root", "hello", [], { client_id: "two", files: [{}] });
  const secondEvent = { ...event(4), client_id: "two", images: ["image"] };
  assert.deepEqual(box.visible([secondEvent]), [plain, first]);
  assert.deepEqual(box.visible([event(5), secondEvent]), [first]);
  first.delivery = "unconfirmed";
  const late = { ...event(6), client_id: "one", images: ["another"] };
  assert.deepEqual(box.visible([late, event(5), secondEvent]), []);
  assert.equal(first.id, 6);
});

test("a failed image-only message can restore the exact files for editing", () => {
  const box = new Outbox();
  const files = [{ type: "image/png" }];
  const message = box.add("root", "", [], { client_id: "one", files });
  message.delivery = "unconfirmed";
  const draft = box.edit(message.key);
  assert.equal(draft.text, "");
  assert.equal(draft.files, files);
  assert.deepEqual(box.visible([]), []);
});

test("a delayed receipt arriving during editing still matches an unchanged retry", () => {
  const box = new Outbox();
  const events = [{ ...event(4), client_id: "one", images: ["image"] }];
  box.add("root", "hello", events, { client_id: "one", files: [{}] });
  assert.deepEqual(box.visible(events), []);
});
