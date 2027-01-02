# Console accounts

**English** / [简体中文](accounts.zh-CN.md)

The standard Docker and Python launches require sign-in. Each instance has its own accounts and one shared lead agent. Only administrators can add users. There is no public sign-up.

## Create the first administrator

Start Mimico. On a new instance or the first upgrade from a version without accounts, open [the local console](http://127.0.0.1:3000/auth.html) or visit `/auth.html` on your server. Upgrading with the same data directory preserves existing goals, history and saved connections. The agent can continue scheduled work while you set up access.

Generate the setup code on the host. Use a private terminal and keep the code out of chat, URLs and logs.

**Docker Compose** — Run this from the directory of the running Compose project.

```sh
docker compose exec -u 1000 -w /opt/app console python -m mimico.accounts setup
```

**Python installation** — Open a second terminal at the repository root. Use the same system account, virtual environment and `MIMICO_HOME` as the running service. The default directory is `.var`.

```sh
python -m mimico.accounts setup
```

Enter the one-time code in the browser within 15 minutes. If it expires, run the command again. Only the newest code works. Choose a username of 2–40 characters starting with an ASCII letter or digit. The remaining characters can also include periods, underscores or hyphens. Choose a unique password of 12–128 printable characters.

## Share access

Open **My account** at `/auth.html`. Under **Manage users**, select **Add user**, choose a role and set an initial password. Deliver it privately and ask the user to change it when they sign in.

| Role | Access |
| --- | --- |
| Member | View shared history and goals, interact with active dashboards, send messages and create new goals. |
| Administrator | All member actions, plus managing existing goals, users, settings, tools and connections. |

**Only add people you trust.** Messages and goals are attributed to the account that submitted them. Members can influence running work. The agent can use its authorized tools in response, which may trigger external actions or incur charges. Use separate instances when people need separate history or permissions over external services.

Administrators can change another user's role, disable or re-enable the account, reset the password or sign the user out on all devices. Each change revokes that user's sessions. You cannot demote or disable yourself. Signing out or disabling an account does not cancel work already submitted to the agent.

## Sessions and recovery

On a personal device, select **Stay signed in for 30 days**. Otherwise the session lasts for the current browser session, up to 24 hours. Use **Sign out** on shared devices. Changing your password signs you out on all devices.

Mimico stores accounts, Argon2id password hashes and session records in `accounts.sqlite` under `MIMICO_HOME`. Preserve this file with the rest of your private data. Docker Compose keeps it on the `data` volume.

If you forget your password, ask an administrator for a reset. A host operator can also recover an enabled administrator account. Replace `USERNAME` with that administrator's username and enter the new password at the prompt.

Docker Compose

```sh
docker compose exec -u 1000 -w /opt/app console python -m mimico.accounts reset USERNAME
```

Python installation

```sh
python -m mimico.accounts reset USERNAME
```

## Remote access

Keep the service port private. Use an HTTPS reverse proxy for browser access. Preserve the public `Host` and set `X-Forwarded-Proto` to `https` at the proxy. Trust forwarded headers only from known proxy addresses. Verify that the browser receives a `Secure` session cookie. Prevent caching of authenticated responses and keep cookies and request bodies out of logs. A hosting platform can still require its own sign-in before the browser reaches Mimico.

For Docker Compose, if the reverse proxy connects from a different address, set `FORWARDED_ALLOW_IPS` in the project's `.env` to the proxy address as seen by the console, then run `docker compose up -d`. The default is `127.0.0.1`. Avoid `*`. Give each instance a separate hostname because cookies are shared across ports on the same host.

Use `GET /healthz` for unauthenticated service checks. [External workers](connectors.md) continue to authenticate with their own Bearer credentials. Protect those routes separately.

## Existing API clients

Console API clients also need to sign in after upgrading. Give each trusted integration a separate account. A member can submit goals and feedback that affect the shared agent. Reserve administrator access for clients that need to manage the instance.

1. Send `POST /api/auth/login` with a JSON body containing `username` and `password`. Use a secret store for these values. Include the `X-Mimico: console` header on every console API request, including sign-in.
2. Keep the returned session cookie in the client's private cookie jar. Send it only to the same Mimico service over HTTPS. Check the signed-in identity with `GET /api/auth/session`.
3. Sign in again on HTTP 401. HTTP 403 means the operation is forbidden or the request does not meet the console's origin and header checks. Do not retry a forbidden request unchanged.
4. Send `POST /api/auth/logout` when finished. An administrator can also revoke every session for that account.

Keep passwords and cookies out of prompts, agent workspaces and logs. An external worker's Bearer token is valid only for its relay routes.
