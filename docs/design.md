# How we design Mimico

**English** · [简体中文](design.zh-CN.md)

**An Agent That Builds Itself.**

*How far can an agent go if it can continuously rewrite itself?*

Mimico stands at the edge of a cliff. It wants a closer look at the flower on the floating island across the gap. It has no wings.

It could build itself a pair and fly across. Or it could build a bridge and walk.

[![Mimico flies on wings it made or walks across a bridge it built. See the animation on the project page.](assets/flight.png)](../README.md)

Both paths lead to the same flower. With wings, Mimico can fly across the next gap. With a bridge, anyone can cross this one. **What will Mimico choose the next time it stands at the edge of a cliff?**

Mimico is an AI agent that can write its own tools, modify its plugins, and create other agents. As it tackles today’s task, what new options can it give itself for tomorrow?

## Give Mimico a goal worth pursuing over time

Imagine you lead a software team. You depend on dozens of open source projects, with new releases every week. Last week, a routine update changed a default setting. Your team discovered just before deployment that the old configuration no longer worked.

You’d like Mimico to keep an eye on these updates. Here’s what you might ask.

> Every Friday, prepare an upgrade brief for the team. Lead with changes that could break our systems. Link to the original sources and suggest ways to test each change. Show me the draft and wait for my approval before you publish.

That tells Mimico why the work matters, what would make the brief useful, and when it needs your approval. Mimico can decide whether to start by reading release notes, comparing configuration files, or writing a small program to spot differences.

Each instance has one **lead agent** that coordinates the work. It can set subgoals, change priorities, and ask you for information it needs. The same agent can take on other work, such as maintaining an open source project. It can decide as it goes which resources to share and which tasks to keep separate.

## How do you know if the first week’s brief helped?

Once Mimico has your list of projects, it needs to read their release notes. You give it a tool to look up releases. It gathers the information, writes a draft, and waits for your approval. Once you approve, it uses a second tool to send the brief to the team. The publishing service returns a message ID.

The ID confirms that the service received the brief. The question you care about is still open. **Did the brief help your team avoid an upgrade failure?**

On Friday afternoon, a colleague points out that the brief missed a required database migration. You highlight the relevant passage and leave a comment. “This upgrade also requires a database migration. There’s a link to a separate migration guide at the end of the release notes.”

That’s useful feedback. You can tell Mimico what happened directly from a dashboard, a replay, or chat. A message wakes a sleeping lead agent and can change a pending decision. A manual pause takes priority. Requests already sent may still go through.

The tools and feedback available to Mimico shape what it can observe and do in the outside world. Looking up releases shows it what changed. Publishing the brief lets it act. A reader’s correction tells it what it missed. You can build these connections over time, starting with a goal and the tools you have.

## What carries over into week two?

Mimico can add the missing paragraph. It can also write a checker that follows links in release notes to find migration guides and lists the projects that need review. Next week, a different agent could review the brief and still use that checker.

Suppose the checker starts flagging lots of migrations that only apply to older releases. Mimico can examine those false alarms, see that the checker ignores which versions a guide covers, and update the code. This is one form of recursive self-improvement (RSI) we want to study. **The agent uses a tool it built to find flaws in its own methods, then applies what it learned to improve the tool itself.** The agent changes the software it uses. The underlying model weights stay fixed.

Tools cost time to build and maintain. For projects your team upgrades once a year, it may be quicker to ask a companion familiar with the project to take a look. The lead agent can do the work itself, create an internal agent, or ask [Codex or Claude Code](connectors.md) for help on a connected device. It can keep a tool it builds for its own use or share it with a companion. Sharing the checker alone doesn’t give a companion permission to publish.

Rewriting a tool can improve the results or introduce new errors. After a few weeks, the team wants to know how many important changes slipped through and whether the suggested tests helped. Mimico can build a dashboard that brings together each brief, the corrections readers sent in, and what happened next. For someone tracking an investment portfolio, the same system could show returns over time and drawdowns. The goal determines what belongs on the dashboard.

## What does Mimico do between Fridays?

It can sleep. The lead agent can schedule its next release check and pick up the work when there’s something new to learn. A goal can stay active for months even if each run lasts only a few minutes. Sending a reply doesn’t automatically complete the goal. Keeping a goal active doesn’t keep the model running. To continue the work, the agent needs a scheduled wake-up or a new message.

After a few months, a handful of important corrections can get buried in the release notes. With [Live Context](../plugins/live-context/README.md), the agent can edit the history the model sees on its next request. It might distill several rounds of discussion into a single rule for the checker. The system keeps goals, original events, and available action records separately so you can go back and check them. A summary can leave out details, and a tool receipt may contain only a status or an excerpt.

After an interruption, first find out where the work stopped. If the model service was temporarily unavailable, the request can be retried later. If the connection dropped just after publication or a device handling the work stopped sending heartbeats, the action may already have succeeded. Check the receipt and, if necessary, ask the external service what happened before deciding whether to retry. Restoring an earlier plugin version can’t recall a brief that’s already gone out.

## Will the Friday brief arrive if the laptop is off?

It depends on where Mimico runs. For a brief that has to arrive on time, run Mimico on an always-on server. You can close the laptop you use to read it. If the laptop itself runs Mimico, work stops while it sleeps or shuts down. Any tools that run only on that laptop go offline too.

**Recovery today.** The [current installation](../README.md#quick-start) runs the console on Linux and starts agents in Docker. Restart with the same options, extensions, and complete `MIMICO_HOME` directory to keep goals, messages, wake times, workspaces, and sessions. Re-enter keys you supplied through the connection dialog. If an agent reported a missing model, reconnect it and wake the agent manually.

Suppose the next check was due at 9 a.m. on Friday and the laptop comes back at 10. The [scheduler](../mimico/engine.py) picks up the overdue wake-up when the service returns. A manual pause stays in effect. After a power loss, a DSH checkpoint indicating a pending model response lets the host queue that session again. If the brief might already have gone out, check the publishing record before resuming.

**Planned Docker Compose workflow.** We want one deployment method for servers and short local trials. On macOS and Windows, Docker Desktop would run Linux containers. Services that were running should come back when the Docker engine starts. After a deliberate stop, running `docker compose up -d` in the same project directory should bring the instance back. A persistent volume should hold the entire data directory. A trusted credential provider should supply secrets again on startup.

Today the repository ships a Dockerfile for the [DSH worker](dsh.md) only. Before shipping a Compose configuration we need to verify that each agent sees only its own workspace, [tools and dashboards stay isolated](sandbox.md), and recreating the containers preserves the instance. The Compose command above describes the intended experience.

## Who decides what Mimico can do?

**Give agents the freedom to build new capabilities. Let people decide what permissions to grant.**

“Show me the draft first” is an instruction to the lead agent. If your team needs to guarantee that every brief gets reviewed before publication, give Mimico a tool that can only save drafts and leave the publish button in human hands. Even if Mimico writes its own publishing program, it will still lack the account permissions to use it.

We call the service that runs the agents, stores goals, schedules wake-ups, and checks permissions the **host**. This division of responsibility guides how we design internet access.

- **Available today.** The default execution containers and program sandboxes have no direct internet access. An administrator can enable [web search](first-steps.md) on the host or [connect a specific HTTPS POST endpoint](extend.md). Programs the agent writes can [combine authorized tools](program-tools.md). For calls involving several agents, the host checks each step and allows only operations that the caller and every tool owner in the chain have permission to perform. Keys entered in the standard connection dialog stay in server memory until the service restarts.
- **What we want to make possible.** You should be able to grant separate permissions to read public documentation, view private projects, and publish on behalf of the team. Mimico should be able to request access. Each request should identify the agent, the destination, the data it would send, and the action it wants to take. One grant could cover repeated actions. Expanding its scope would require your consent again. If you revoked publishing access, the checker and past briefs would remain available. The host would reject the next attempt to publish.

To support this, we plan to let the trusted host or an optional extension store credentials across restarts, manage OAuth authorization and renewal, and forward requests within the approved scope. With a connection ID, an agent could study the API and write its own programs. Secrets should stay with the trusted service. Sending a private draft to the wrong recipient can cause harm even if the key stays secret. That’s why permissions need to cover both what an agent can do and where it can send data.

## What belongs in the product?

Imagine a second team wants to monitor the temperature in a refrigerated warehouse. What would they find useful in the first team’s work?

Both teams need to schedule wake-ups, call tools, save results, and contact someone when something goes wrong. Only the first team needs to find migration guides. That distinction helps us decide where a capability belongs.

| Where it belongs | What goes there |
| --- | --- |
| Goals, constraints, and deployment settings people choose | Deadlines, budgets, and actions that require approval |
| Agent workspace | Review methods, tools the agent builds, division of work, memory strategies, and dashboards |
| Shared host and replaceable plugins | Isolated execution, permission checks, activity records, scheduled wake-ups, and recovery |
| Optional examples and independent test environments | Sample data, walkthroughs, and domain-specific evaluations |
| External management systems | Multiple tenants, organization permissions, and management of multiple instances |

Today, the lead agent and internal agents use the [minimal DeepSeek Harness profile](dsh.md) by default. Plugins give them a starting point they can adapt. Agents can rewrite their own workspace plugins. If a plugin fails to initialize, the system can [try an earlier version](../plugins/revisions/README.md). Administrators install extensions that have access to host resources.

The same principle guides the interface. On the floating island you see when you open Mimico, companions represent agents, the workshop holds tools, and the observatory leads to dashboards. Open the dashboard to see what the brief missed this week. Open a replay to find out how Mimico reached a decision. You can open chat at any time to change direction.

When assessing autonomy, distinguish the resources people supplied at the outset, the help they gave during the run, and the tools and dashboards the agent built itself. If an experiment reveals a gap, identify the common problem worth solving before changing the product. Keep solutions specific to that experiment out of the core and the system prompt.

## Design decisions

When a core decision changes, update this page and the [Chinese edition](design.zh-CN.md) together. Record why the decision changed and how it affects existing behavior. Once a proposal ships, link to the implementation or the steps for verifying it.

| Version | Decision | Reason |
| --- | --- | --- |
| v1 | People set goals, constraints, and permissions. The lead agent chooses how to work and organize its team. User-authorized internet access remains a design goal. | Agents need real-world feedback to develop new capabilities, and people need control over how agents affect the world around them. |
| v2 | Favor always-on servers for ongoing work and local machines for short trials. Plan for Docker Compose while retaining the current Linux launch process. | A powered-off machine misses scheduled work. Recovery should preserve progress and avoid repeating actions with unknown outcomes. |
