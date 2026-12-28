// Local feedback is never part of the activity log or persisted in browser storage.
// The server assigns a durable event ID when it accepts a message.
export class Outbox {
  #messages = new Map();
  #next = 0;

  add(agent, text, events) {
    const message = {
      key: ++this.#next,
      kind: "feedback",
      agent,
      text,
      ts: Date.now() / 1000,
      after: events[0]?.id ?? 0,
      delivery: "sending",
    };
    this.#messages.set(message.key, message);
    return message;
  }

  edit(key) {
    const message = this.#messages.get(key);
    if (message?.delivery !== "unconfirmed") return;
    this.#messages.delete(key);
    return message.text;
  }

  // Events arrive newest first. Polling can see a write before its POST
  // returns. Pair each such event with at most one outstanding submission.
  visible(events) {
    const latest = events[0]?.id ?? 0;
    const messages = [...this.#messages.values()];
    const claimed = new Set(messages.map((m) => m.id).filter(Boolean));
    const visible = [];
    for (const message of messages) {
      if (message.id) {
        if (message.id > latest) visible.push(message);
        // Keep the ID reserved while another identical send is in flight.
        else if (
          !messages.some(
            (m) =>
              !m.id &&
              m.after < message.id &&
              m.agent === message.agent &&
              m.text === message.text,
          )
        )
          this.#messages.delete(message.key);
        continue;
      }
      const match = events.find(
        (e) =>
          e.id > message.after &&
          !claimed.has(e.id) &&
          e.kind === "feedback" &&
          e.agent === message.agent &&
          e.text === message.text,
      );
      if (!match) visible.push(message);
      else {
        claimed.add(match.id);
        if (message.delivery === "unconfirmed") message.id = match.id;
      }
    }
    return visible;
  }
}
