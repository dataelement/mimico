# Live Context

Load `/opt/mimico/plugins/live-context/patch.yml` via the Python SDK's `patches` option with `plugins/` mounted read-only at `/opt/mimico/plugins`. The plugin registers one native DSH tool. It adds no system prompt and has no network or file dependency.

- `live_context({})` reports token usage and lists visible event IDs and kinds in display order. IDs can be out of numeric order after an edit.
- `live_context({"start": 15, "end": 22, "text": "…"})` replaces the inclusive visible range with an agent-authored note. Omit `end` for a single event. Use IDs from the current listing. A range may contain user text, agent notes, assistant replies and complete tool exchanges. System and runtime messages and partial tool exchanges are protected.

For each wake, Mimico supplies the configured window, maximum output, input budget and automatic compaction threshold. The last reported prompt includes cached input. DSH estimates current usage again after an edit, before adding this tool's receipt. The two numbers can differ. When the provider omits usage, the estimate is still available. Standalone SDK users may see unknown limits.

DSH records a `user/message` with source `live-context`, a replacement `surfaceOp` and `sourceEventSeqs`. This changes the next request without deleting the original events. A note is labeled as agent-authored even on routes that expose only the user role. The same DSH home and resumed session retain edits. A new session starts fresh. Edits are not secure deletion and do not independently disable DSH’s automatic compaction.

## Offline integration test

Run from the repository root with the cached image. The SDK talks to a synthetic Messages endpoint on loopback inside the container. No credentials or model service are needed.

```sh
docker run --rm --pull=never --network=none --read-only --cap-drop=ALL \
  --security-opt=no-new-privileges --user "$(id -u):$(id -g)" \
  --tmpfs /tmp:rw,exec,nosuid,nodev,size=256m,mode=1777 \
  --tmpfs /work:rw,exec,nosuid,nodev,size=64m,mode=1777 \
  --mount "type=bind,src=$PWD/plugins,dst=/opt/mimico/plugins,readonly" \
  --entrypoint python mimico-harness:0.3.0rc2 \
  -I -u /opt/mimico/plugins/live-context/offline.py
```

The test inspects model requests, tool pairing and the session log. It restarts the SDK and resumes the same session to verify the projection survives.
