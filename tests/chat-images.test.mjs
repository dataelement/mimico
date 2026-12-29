import assert from "node:assert/strict";
import test from "node:test";
import { imageError, imageProblem, submissionId } from "../web/chat-images.js";

const image = (mb = 1, type = "image/png") => ({ size: mb * 1024 * 1024, type });

test("attachment validation accepts each allowed format at the count and byte limits", () => {
  assert.equal(imageProblem([image(8), image(2, "image/jpeg"), image(1, "image/webp"), image()]), undefined);
  for (const files of [
    [image(8), image(4), image()],
    [image(9)],
    Array(5).fill(image()),
  ]) assert.equal(imageProblem(files), imageError("image_limit"));
});

test("empty and unsupported images fail before submission", () => {
  for (const file of [image(0), image(1, "image/svg+xml"), image(1, "image/gif"), image(1, "text/plain")])
    assert.equal(imageProblem([image(), file]), imageError("image_invalid"));
  assert.equal(imageError("toString"), undefined);
});

test("image submissions receive opaque independent client IDs", () => {
  const id = submissionId();
  assert.match(id, /^[0-9a-f]{32}$/);
  assert.notEqual(id, submissionId());
});
