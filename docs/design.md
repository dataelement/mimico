# Mimico design principles

**English** / [简体中文](design.zh-CN.md)

Mimico is an autonomous agent for long-term goals. It can revise its tools, strategies, and plugins and use the resulting capabilities to improve subsequent decisions. We study this form of software-level recursive self-improvement (RSI) while keeping the underlying model weights fixed. **We judge a change by its effect on the goal. Improvement is never guaranteed.**

## People set goals and permissions. The lead agent chooses the approach.

People define the primary goals and constraints. The lead agent can set subgoals, choose actions, schedule its next wake-up, and revise plans in response to feedback.

All [console accounts](accounts.md) on an instance share its lead agent and history. Members can submit goals and feedback. Administrators can pause work at any time and manage existing goals, accounts, settings and permissions. The host checks each user's access. A member's request can still lead the agent to use authorized tools and incur costs.

One lead agent per instance can work across multiple domains. It decides how to group capabilities, what to do itself, when to create internal agents, and what to delegate to [connected external agents](connectors.md). The system imposes no fixed domain boundaries, agent roles, or tool groups.

## Tools determine what the agent can do and observe

Users provide goals and tools without a separate environment setup step. A tool can change external state, collect feedback, or do both. A successful operation confirms execution. Assessing progress requires evidence tied to the goal.

The lead agent can [write programs that combine authorized tools](program-tools.md) to carry out its plans. Creating, combining, or sharing tools grants no additional permissions. The host isolates code, holds credentials, and checks each registered tool call.

DSH agents can use [public HTTPS](docker.md#network-access) by default. Programs can send data they can read. For an authenticated operation the lead agent [defines a tool](../integrations/http_tools.py). An administrator reviews the method and destination for each operation. They can enter a key or select a compatible connection. [Reusing credentials](../integrations/credential_reuse.py) requires separate approval for each tool. Only the host attaches those credentials to calls. Revocation blocks future calls. Offline mode disables both the public proxy and these agent-defined HTTPS tools. For [OAuth 2.0](docker.md#oauth-20), the agent chooses the service, operation and scopes. An administrator verifies them. A trusted host adapter manages authorization and renewal. A second operation needs separate consent even if it uses the same account.

## Human feedback guides the next action

The home screen shows current activity. Chat and management controls open on demand. The lead agent can build dashboards and choose which results to show for each goal. Each dashboard opens in its own browser tab so people can compare results while keeping the conversation open.

People can give feedback through dashboards, activity records, or chat without classifying it. Feedback wakes a sleeping lead agent. A manual pause takes priority. The agent can ask for help when it lacks a capability or permission.

Chat messages and new goals can include images. The host stores processed images in the instance database and keeps references in the conversation. When calling a vision model, it resolves only recent images addressed to the receiving agent.

## Long-term goals allow intermittent execution

The lead agent can wait for a scheduled wake-up, an external result, or a message. Sending a reply does not complete a goal. [Live Context](../plugins/live-context/README.md) reports usage and limits so the agent can decide what to retain. DSH compacts the context automatically as it approaches the configured input budget. The host preserves goals, events, and action records separately.

Each agent can schedule one wake-up at a time. A new time replaces its previous one. The console reads the time and reason from the scheduler. Plans mentioned only in chat stay out of the schedule.

Use an always-on server for continuous work and local machines for short trials. [Docker Compose](docker.md) persists working state and the master key in separate volumes. Connections are restored before scheduling resumes. Pending model requests with a checkpoint can resume. Check the outcome of uncertain external actions before retrying.

## Keep the core general

[DeepSeek Harness](dsh.md) runs the model and tool loop. The host manages workspaces, scheduling, isolation, permissions, and recovery. Replaceable plugins supply initial capabilities. Agents can [rewrite their own workspace plugins](../plugins/revisions/README.md).

Domain rules belong in goals, tools, workspaces, or standalone examples. We add capabilities to the core and system prompt only after confirming they serve a general need. External systems manage tenants, organizational permissions, and multiple instances.

To assess autonomy, record what people supplied in advance, where they intervened, and what the agent accomplished independently.

## Design decisions

| Version | Decision and rationale |
| --- | --- |
| v1 | People define goals and permissions. The lead agent chooses its approach to preserve room for exploration. |
| v2 | Prefer servers for ongoing goals so a local shutdown does not interrupt scheduled work. |
| v3 | [Compose and encrypted credential storage](docker.md) now restore connections across container replacement. Manual installations retain a memory-only option. |
| v4 | To let agents explore new services, [DSH sessions](dsh.md) now get public HTTPS access by default, including on upgrade. Use `offline` to keep the previous restriction. |
| v5 | [Model settings](../tests/test_context_runtime.py) replace the fixed 65,536-token window. Live Context and DSH share one budget so manual edits and automatic compaction use the same limits. Existing connections without limits default to 128,000 tokens and 4,096 output tokens. |
| v6 | [Tool authorization](../tests/test_http_tools.py) separates defining an operation from granting it access. Owners can connect a key or token in chat without editing the deployment. Existing host connections keep their permissions. |
| v7 | [Browser authorization](../integrations/oauth_browser.py) and [token renewal](../integrations/oauth2.py) let agents build authenticated tools without receiving credentials. [Grants](../tests/test_tool_grants.py) bind each operation to one account. Existing keys and Bearer tokens still work. |
| v8 | [Dashboard links](../scripts/ui_check.py) now open a new tab to preserve the original view. Existing links still work, and each tab keeps its own feedback draft. |
| v9 | To help people see when work will resume, [Schedule](../web/app.js) now shows current activity and upcoming wake-ups, flags automatic retries, and lists paused entries separately. Viewing it leaves the schedule unchanged. |
| v10 | [Image attachments](../mimico/chat_images.py) let people give visual feedback directly to the lead agent and internal agents. Keeping image data out of session history limits repeated transfers. Text messages and external agents keep their existing behavior. |
| v11 | [Credential reuse](../tests/test_credential_reuse.py) avoids retyping keys without extending existing permissions. Replacing or revoking the source invalidates dependent approvals. [Keyless search](../web/connections.js) now has an explicit switch. Existing settings are preserved. |
| v12 | [Console sign-in](accounts.md) lets trusted people share an agent without giving every visitor administrative access. New and upgraded installations require one-time administrator setup. Existing goals, schedules and saved connections stay in place. |
