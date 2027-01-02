# Running Mimico with Docker Compose

**English** / [简体中文](docker.zh-CN.md)

Use a trusted Docker host. The console has access to the Docker socket and can control that engine. Keep the console private. Anyone who controls the engine can read both volumes.

## Start and resume

Use Docker Engine 26 or later with a current Compose V2 plugin. Prefer an up-to-date engine. On macOS or Windows, start Docker Desktop in Linux container mode. Only Linux x86-64 has been tested. Docker must support volume subpaths, resource limits and the local Unix socket. If that socket lives elsewhere, set `MIMICO_DOCKER_SOCKET` to its path.

Review [network access](#network-access) before first use or an upgrade. Public HTTPS is enabled by default. Run this command from the repository root.

```sh
docker compose up -d --build
```

Open [Mimico](http://127.0.0.1:3000/). For a new instance or an upgrade from a version without accounts, generate a setup code after the console starts.

```sh
docker compose exec -u 1000 -w /opt/app console python -m mimico.accounts setup
```

Enter the code within 15 minutes to [create the first administrator](accounts.md). Sign in to manage users or configure the model. Keep the project name stable. The default is `mimico`. A different name selects different volumes, including a separate account database.

The console binds to host loopback only. Set `MIMICO_PORT` to change the published port. For remote access, use an HTTPS reverse proxy and keep the service port private. Use `GET /healthz` for health checks without a login.

| Operation | Command |
| --- | --- |
| Check readiness | `docker compose ps` |
| Inspect startup errors | `docker compose logs --tail 60 console` |
| Stop deliberately | `docker compose stop` |
| Restart with existing data | `docker compose up -d` |

The service uses `restart: unless-stopped`. After a reboot, Docker must start first. A local instance cannot work during sleep or shutdown. Use an always-on server when schedules matter. Reopening an existing goal does not require submitting it again.

A pending model request with a saved checkpoint can resume. The scheduler processes overdue wake-ups after startup. Paused agents stay paused. Check external receipts before resuming an interrupted operation with an unknown outcome. The system cannot guarantee exactly-once execution across independent services.

## Network access

By default (`MIMICO_NETWORK=public`), the lead agent and internal agents can reach public sites and APIs from DSH Bash, including after an upgrade. Clients such as Python’s `urllib.request` use the worker’s local `HTTPS_PROXY` while running actions after a successful model response. The console resolves each destination and connects to a checked public IP on port 443. Private addresses and other ports are blocked. Each tunnel has a 120-second time limit and a 32 MiB limit across both directions.

**Programs can send any data they can read.** The proxy checks the destination without inspecting tunnel contents or adding credentials. To disable this access, set `MIMICO_NETWORK=offline` in the repository’s `.env` before starting Compose. Run `docker compose up -d` to apply changes. For manual Linux installs, export the variable before launching Mimico. Offline mode also disables agent-created HTTPS tools. Model requests and host-configured tools, including optional search, work in either mode.

If your network requires an upstream proxy, set `HTTPS_PROXY` in the console process to an HTTP proxy URL without credentials. It must accept CONNECT to numeric IPs. A custom `SSL_CERT_FILE` in the console supplies public CA certificates to the worker. The original file and proxy address stay in the console.

Workers still use `--network=none` to prevent direct external connections. At startup DSH accepts known inactive Linux tunnel devices on Docker Desktop. An active non-loopback interface or an unrecognized device fails the isolation check. Short-lived Python jobs have no proxy.

## OAuth 2.0

1. Open the tool's connection card. Compare the API method and URL, authorization page, token endpoint and requested permissions with the provider's documentation. Decline untrusted requests.
2. Copy the **exact callback URL** into your provider's app settings. Use the same browser and origin for the entire flow. For a local installation, open Mimico on `http://127.0.0.1:3000` if the provider allows loopback callbacks. For a server, use a stable authenticated HTTPS origin. Preserve the public host and scheme when proxying to the console. Disable query logging for `/oauth/callback/` and request body logging for the console.
3. Enter the app's client ID and, for a confidential client, its client secret in the form. Sign in on the provider's website. A successful callback wakes the lead agent unless paused. A pending login expires after ten minutes or a restart.
4. A second operation on the same API host can refer to this grant. Review it separately in the console. Approval allows repeated calls to that method and path. A new permission scope needs a new grant. Reconnecting or removing the primary connection disconnects dependent operations. Removing a local connection does not revoke the account at the provider.

The [OAuth adapter](../integrations/oauth2.py) supports authorization code with S256 PKCE, Bearer tokens, and basic, form-post or public clients. The provider must support a GET callback and the requested scopes. Mimico checks for expiry on use, renews when a refresh token is available, and persists rotated tokens before calling the API. It never automatically replays a business request after HTTP 401. If renewal is rejected, reconnect from the card. See the [two-wake test](../tests/test_dsh_oauth.py).

## Credentials and backups

The lead agent can request an API key or an existing Bearer access token for a fixed HTTPS operation. Review the domain, path and method in the chat card before connecting. The agent controls query parameters and JSON bodies and may call that operation repeatedly. Only authorize services you trust. The host adds the headers, checks the public IP on every call, and does not follow redirects. Credentials stay in the vault. Administrators can review tool definitions and connection status, replace credentials or revoke access under **Tools**.

When the host, header names and authentication schemes match, you can select a previously connected tool and approve reuse. The vault stores a reference to the original credential. Revoking one dependent tool leaves the others connected. Replacing or revoking the source requires a new approval for every dependent. Model and search keys are excluded. A trusted extension can opt in through [`add_service`](../integrations/connections.py) by specifying `reuse` with one public `host` and a `headers` mapping from each service field to its API key header. Only GET operations on that host qualify.

The console loads the connection, search and onboarding extensions. The `web_search` tool starts disabled. The server uses AES-256-GCM to encrypt the model address, ID and key, paid search credentials, configured tool tokens and registered service fields. The host decrypts them in memory before scheduling work. Removing a connection clears the current saved credential. It does not revoke credentials at the provider or erase backups.

| Default volume | Contents |
| --- | --- |
| `mimico_data` | `/data` contains console accounts, goals, events, agent files, DSH sessions, apps and the encrypted `connections.enc` file. |
| `mimico_keys` | `/keys/master` holds a private 32-byte key generated on first start. |

**Never use `docker compose down -v` to restart.** It deletes both volumes. Stop the console before backing up. Keep the key backup separately protected. Restore both volumes with the original owner and permissions. If the key is missing or wrong, startup fails to protect existing ciphertext. Restore the matching key or replace the credentials at their providers. Encryption covers connection settings only. Protect messages and workspace data separately.

The DSH worker and short-lived Python jobs get only their own volume subdirectories. They have no access to the Docker socket, the master key or the console database. Short jobs retain a system-call allowlist and time and resource limits. The console probes the worker before scheduling. Check Docker permissions, the local image and support for volume subpaths if this probe fails.

## Existing Linux installations

Manual installs can keep using the [Linux startup process](../README.md#quick-start). With `integrations.connections` enabled, set `MIMICO_VAULT_KEY_FILE` to an absolute path outside `MIMICO_HOME`. The file must contain exactly 32 random bytes, belong to the service user, have no group or other permissions and have no links. To initialize once, run as that service user in a private directory.

```sh
export MIMICO_VAULT_KEY_FILE="$HOME/.mimico-master"
python3 -c 'import os; f=os.open(os.environ["MIMICO_VAULT_KEY_FILE"],os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600); os.write(f,os.urandom(32)); os.close(f)'
```

Keep this setting on every startup. Without a key file, new manual installations keep dialog credentials in memory. Re-enter any formerly memory-only credentials once. Host-managed credentials take priority. Compose creates separate volumes and does not import a manual installation automatically. Stop the old instance before connecting another one to the same external services.

## Verification

`python3 scripts/check_compose.py` from the repository root creates an isolated project, sets up an administrator, uses a local mock provider and real DSH workers, replaces the console, verifies account, credential, session and workspace recovery, removes credentials and restarts again. It deletes only its generated project and test volumes. The initial build needs network access. No real model key is required.
