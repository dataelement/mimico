# How we design Mimico

**English** · [简体中文](design.zh-CN.md)

**An Agent That Builds Itself.**

*How far can an agent go if it can continuously rewrite itself?*

In the story on the project page, Mimico wants to reach another island. It starts without wings. A person can point to the destination and supply some materials. Mimico gets to choose whether to build wings, build a bridge, or ask a companion for help. What interests us most is how it will cross the next gap.

**Give the agent the freedom to build capabilities. Keep people in control of what it can access and do on their behalf.**

## Start with a goal

People describe the outcome they want, the constraints that matter, and the tools available to get started. The lead agent can set intermediate goals, explore alternatives, change the division of work, and ask for help when it lacks information or permission. Its plans should respect the goals and constraints people set. The host or external service must enforce hard limits.

One instance has one lead agent. It can work across domains, handle everything itself, create internal agents, or delegate to connected external agents. It decides how to share the tools and apps it builds. The administrator controls access to external services. There is no need to settle the boundaries between domains, roles, memory systems, or workflows in advance.

Suppose Mimico tracks open source projects and writes a weekly digest. It could use one set of research tools for both jobs, delegate release checks to a companion, and take that work back next week. Sharing a research tool gives the companion no authority to publish the digest.

## Learn from what happens

People can give Mimico a tool without first defining an environment. A tool can change something in the world, observe an outcome, or do both. The available tools determine what the agent can do and what it can know. A publishing endpoint can confirm that an article went live. To learn whether it helped readers, Mimico needs feedback from readers.

External tools provide access to the world. Mimico can write programs that [call and combine these tools](program-tools.md), then save a useful approach as a new tool. The host checks each call. When a program combines tools written by several agents, it can use only permissions shared by the caller and every tool owner in the chain.

Human feedback takes priority. A person can flag a problem in chat, in a replay, or on a dashboard without classifying the feedback first. A message wakes a sleeping lead agent and can change a pending decision. A manual pause takes precedence. An action already dispatched to an external service may still complete.

## Change how the next attempt works

Mimico explores recursive self-improvement (RSI) in software. It can change its tools, plugins, and how it manages context while the underlying model weights stay fixed.

Editing a digest helps the readers of that issue. If Mimico keeps missing breaking changes, it can write a release checker for future reviewers. Suppose the results then help Mimico discover flaws in the check itself and build a better checker. That is the recursive process we want to study.

Changes can make things worse. Judge them by the outcome that matters. How many breaking changes still go unreported? Can readers upgrade successfully? Counts of rewrites, agents, or model calls cannot answer those questions. When the existing tools suffice, finishing the job is a good outcome. Mimico has no obligation to run experiments just to demonstrate progress.

## Let long-running work stop and resume

The lead agent can schedule a wake-up for when useful feedback is likely to arrive. An active goal, a running agent, and a successful external action are three separate facts. A reply does not close a goal. An active goal alone does not guarantee another wake-up.

The lead agent needs control over its working memory. [Live Context](../plugins/live-context/README.md) lets it edit the history shown to the model on its next request. Original events, goals, and action receipts remain available separately. Even if the agent condenses a failed attempt into a single sentence, someone investigating it can still inspect the original receipt.

A model request can be retried after a temporary outage. A lost device heartbeat or a dropped connection just after publishing leaves a different question open. Did the action already happen? Check the receipt. If it is missing or inconclusive, verify the result with the external service before trying again. [Workspace plugin fallback](../plugins/revisions/README.md) can recover from a startup failure. It cannot undo an external action.

## Show people the outcome

The island gives people a quick sense of what Mimico is doing. Companions, the workshop, and the observatory reflect actual agents, tools, and dashboards. Chat stays within reach. Management details appear on demand.

**The agent can build a dashboard around the goal.** A publisher may care about articles and reader feedback. An investment researcher may want a return curve and drawdown. The product provides ways to publish a view, inspect it, replay work, and give feedback. The agent chooses what to show. When presenting results, distinguish a bundled example, a report supplied by an external service, and an app the agent built during the run.

## Keep the core general

By default, the lead agent and internal agents use the [minimal DeepSeek Harness profile](dsh.md). The host keeps goals and receipts, schedules wake-ups, isolates execution, and checks permissions. Plugins offer a starting point people can replace. Agents can rewrite their own workspace plugins. Administrators install trusted host extensions. [External agents](connectors.md) work on their own devices. If a device goes offline, an outstanding result can remain unknown until reconciled.

When deciding where a feature belongs, ask yourself, **would it still help with a completely different goal?**

| Example | Where it belongs | Why |
| --- | --- | --- |
| Posting frequency, check intervals, or spending limits | Goals, constraints, or deployment settings | Different goals can call for different limits. |
| Selecting sources, checking releases, or showing reader feedback | Agent workspace, tools, or dashboard | The agent can adapt these methods as it sees results. |
| Onboarding exercises, sample data, or domain benchmarks | Optional examples or independent test environments | The main agent should encounter the problem without a built-in solution. |
| Calling authorized tools from programs, saving receipts, or recovering from failures | Shared host or plugin | The same mechanism serves unrelated domains. |
| Tenancy, organization access, or managing a fleet of instances | Surrounding deployment and management systems | One instance still needs only one lead agent. |

When an experiment exposes a gap, identify the general need and agree on it before changing the product. Keep strategies, answers, and interventions specific to a trial out of the core and system prompt. When assessing autonomy, distinguish the starting resources from later human help and the work the agent did independently.

## Network access and credentials

**Today.** The default execution containers and local program sandboxes have no direct internet connection. Agents and their programs can reach external services through authorized host tools. An administrator can enable [search and connections](first-steps.md) or [configure a fixed HTTPS POST endpoint](extend.md). Credentials entered in the standard connection dialog live in server process memory.

**Design direction.** People should be able to grant their agents internet access. Reading public documentation, reading private account data, and publishing on behalf of an account should be separate grants. An agent can request access. People should be able to see the destinations, permitted operations, and agents covered by a grant, and revoke it later. A grant can cover repeated actions. Broadening it needs fresh consent.

For instance, an administrator could allow the agent writing the digest to read public release notes without giving it account credentials. If the agent then wrote a publishing tool, it would still need permission to publish. Revoking that grant should block the next submission while leaving the tool's code and previously published articles intact.

We plan to let the trusted host or an optional extension store credentials across restarts, manage OAuth authorization and renewal, and forward requests within the approved scope. Given a connection identifier, an agent could study API documentation, write programs, and combine tools. Secrets must stay out of model context, generated code, and receipts. Hiding a token alone cannot prevent an unintended publication. The destination and content of requests also matter. These features are still at the design stage.

## Keeping this document current

When a core decision changes, update the relevant section and the Chinese edition in the same change. Explain the reason, the limits of the decision, and its effect on existing behavior. Keep proposals separate from shipped behavior and link to the implementation or verification steps once available. Routine fixes and setup instructions belong in their own documentation.

| Version | Decision | Reason |
| --- | --- | --- |
| v1 | People set goals, constraints, and permissions. The lead agent chooses its methods and organization. User-authorized internet access is a design goal. | The agent needs feedback from the world, and people need control over its effects on that world. |
