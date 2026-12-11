# Deploying LORE on Floo

[Floo](https://getfloo.com) is a hosted platform for running web apps in
production, with managed Postgres, secrets, logs and scheduled jobs, managed
through its remote MCP server or API. This guide runs LORE's multi-user mode
on Floo instead of on your own VM: the same image and environment as
[server.md](server.md), with Floo's managed Postgres as the central database
and an external Ollama (or other embedding server) for embeddings.

| Piece | Where |
|---|---|
| Web app | A Floo app built from `deploy/Dockerfile`, running `lore ui --host 0.0.0.0 --port 8000` |
| Worker | A second process (or app) from the same image, running `lore worker` |
| Central database | Floo managed Postgres, reached through `LORE_DATABASE_URL` |
| Libraries | A persistent volume mounted at `/data`, shared by web and worker |
| Embeddings | An Ollama you run somewhere reachable, via `LORE_OLLAMA_HOST` |
| Secrets | Floo environment variables / secrets, never committed |

> **Read this first: `/data` must persist.** Postgres holds only the central
> database (users and the job queue). Each person's library (SQLite, graph
> and vector stores, uploads) lives under `LORE_DATA_DIR` (`/data` in the
> image). Deploy only with a persistent volume mounted there and shared
> between the web and worker processes, and confirm a redeploy keeps it
> before inviting anyone. Without that, libraries are lost on restart even
> though accounts survive in Postgres.

## 1. Connect your agent to Floo

Floo is managed through its remote MCP server at
`https://api.getfloo.com/mcp` (Streamable HTTP). Add it to your agent's MCP
config, using OAuth when your client supports it, or a Floo API key as a
Bearer token:

```json
{
  "mcpServers": {
    "floo": {
      "url": "https://api.getfloo.com/mcp",
      "headers": { "Authorization": "Bearer ${FLOO_KEY}" }
    }
  }
}
```

Keep `FLOO_KEY` in your client's secret store, not in the repository. See
the [Floo MCP guide](https://getfloo.com/docs/guides/mcp).

## 2. Create the app and its Postgres database

Ask your agent (through the Floo MCP tools) to:

1. Create an app from this repository, building `deploy/Dockerfile` from the
   repository root, with the start command
   `lore ui --host 0.0.0.0 --port 8000` and health check `GET /healthz`.
2. Provision a managed Postgres database for the app.
3. Attach persistent storage at `/data` (see the warning above).
4. Add a worker process from the same image and environment, running
   `lore worker`, sharing `/data` and the database. Book processing runs in
   the worker; without it uploads queue but never finish.

## 3. Environment and secrets

Set these as Floo environment variables / secrets. The full production list,
with how to make each secret, is in
[`deploy/.env.example`](../../deploy/.env.example) and
[server.md](server.md#2-srvloreenv); sign-in providers are in
[auth-setup.md](auth-setup.md).

| Variable | Value |
|---|---|
| `LORE_MULTI_USER` | `1` |
| `LORE_DATABASE_URL` | The Floo Postgres URL, as a SQLAlchemy URL: `postgresql+psycopg://user:password@host:5432/dbname` (rewrite a `postgres://` URL Floo hands you to this form) |
| `LORE_DATA_DIR` | `/data` (the image default; the persistent volume) |
| `LORE_BASE_URL` | Your public `https://` address on Floo (or your custom domain). Secure cookies follow it, so it must be the address people actually open |
| `LORE_TRUST_PROXY` | `1`, so the client's address comes from `X-Forwarded-For` for rate limits |
| `LORE_SESSION_SECRET`, `LORE_CSRF_SECRET` | Two different random values, at least 32 characters each: `python3 -c "import secrets;print(secrets.token_urlsafe(48))"` |
| `LORE_KEY_ENCRYPTION_KEY` | From `lore admin generate-master-key` (run it once against the image). Keep a copy off Floo, in a password manager: losing it loses every stored AI key |
| `LORE_OLLAMA_HOST` | Your external Ollama, e.g. `https://ollama.example.com` (next section) |

Optional, as on the VM: `LORE_GOOGLE_CLIENT_ID` / `LORE_GOOGLE_CLIENT_SECRET`
(and the GitHub pair) for sign-in, `LORE_RESEND_API_KEY` and
`LORE_MAIL_FROM` for email sign-in links. Invite-only sign-up is the
multi-mode default.

Do not set `POSTGRES_PASSWORD` or `CLOUDFLARE_TUNNEL_TOKEN`: those belong to
the Compose stack on the VM. Floo terminates HTTPS and routes to the app, so
there is no tunnel and no published port to manage.

## 4. Embeddings: an external Ollama

The Compose stack bundles Ollama for `nomic-embed-text` embeddings; on Floo
that service does not come along, so point LORE at an Ollama you run
somewhere the app can reach over HTTPS:

```bash
LORE_OLLAMA_HOST=https://ollama.example.com
```

LORE pulls `nomic-embed-text` there itself on first start, through Ollama's
API. Keep that Ollama private (firewall or an authenticated proxy): anyone
who can reach it can use it. Do not expose a home Ollama to the internet
just for this.

Alternatively, embed through any OpenAI-compatible server instead of Ollama
by setting `LORE_EMBED_BASE_URL` (its `/v1` address), `LORE_EMBED_MODEL` and,
if it needs one, `LORE_EMBED_API_KEY`. The model must return 768 dimensions
when asked, and you must choose before adding books: vectors from two models
do not compare (see [Settings](../self-hosting.md#settings)).

## 5. Migrate, deploy, verify

Run migrations once before the web app first serves (and on every upgrade,
before the new web process takes traffic). It is safe to repeat:

```bash
lore migrate
```

Then deploy the web and worker processes and check:

1. `GET /healthz` on your public address answers `{"ok": true}`.
2. The Floo logs for the web process show no database or Ollama errors, and
   the worker is running (a queued book moves past its first step).
3. Create the admin account / sign in, add a small book, and confirm it
   finishes processing and can be asked about. That exercises Postgres,
   `/data`, the worker and embeddings end to end.
4. Redeploy once and confirm the library is still there. This is the
   persistence check from the warning at the top; do it before inviting
   anyone.

## Upgrading and backups

Upgrade by deploying a new build of `deploy/Dockerfile` from the updated
checkout, running `lore migrate` before the new web process serves, as in
step 5.

Back up both halves: Floo's Postgres backups cover accounts and the job
queue, but libraries live on the `/data` volume, so snapshot or copy that
too, and keep `LORE_KEY_ENCRYPTION_KEY` somewhere separate from both. A
restore needs all three to line up.

## How this differs from the VM deploy

- No VM, Docker host, Cloudflare Tunnel or `deploy/update.sh` to maintain;
  Floo builds, routes HTTPS and keeps logs.
- Postgres is managed instead of the `db` Compose service.
- Ollama is external instead of a Compose service, and the worker is a
  second Floo process instead of a Compose service.
- Everything else (multi mode, environment, secrets, migrations) is the
  same as [server.md](server.md). If you outgrow this, that guide is the
  way back to a machine of your own, and the data moves with `/data` plus a
  Postgres dump.
