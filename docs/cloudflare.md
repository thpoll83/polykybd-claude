# Cloudflare: telemetry collector, agent relay and poly-geo

Used by PolyKybdHost (deploys) and polykybd-telemetry-data (export, usage alert).

Three Workers on the maintainer's Cloudflare account (`*.polykybd.workers.dev`), all in
PolyKybdHost: the telemetry collector (`telemetry-collector/`), the agent relay
(`agent-relay/`, Claude Code cloud sessions to the agent keys) and poly-geo
(`geo-lookup/`, the host's online location lookup). Two API tokens, each in ONE repo's
Actions secrets. Names and scopes only here, never a value.

| Cloudflare token | Permissions | Secret `CLOUDFLARE_API_TOKEN` in | Used by |
|---|---|---|---|
| `github-action-polyhost` | "Edit Cloudflare Workers" template + D1 Write (Workers Scripts Write, Account Settings Read, ...) | PolyKybdHost | `deploy-telemetry.yml`, `deploy-agent-relay.yml`, `deploy-geo-lookup.yml` |
| `telemetry-data read` | D1 Read, Account Analytics Read | polykybd-telemetry-data | `export.yml` (daily export), `usage.yml` (usage alert) |

- ⚠️ **Deleting the wrong one breaks deploys silently until the next push.** On
  2026-11-13 the deploy token was deleted while cleaning up the read token; the relay's
  first deploy failed with `Authentication error [code: 10000]` and `Invalid access
  token [code: 9109]`. Keep the deploy token out of polykybd-telemetry-data: it can
  change Workers.
- ⚠️ **Cloudflare answers Python's default User-Agent (`Python-urllib/3.x`) on
  workers.dev with 403 `error code: 1010`.** curl passes, so a curl smoke test does
  not catch it. Every client of the relay sends its own User-Agent (`cloud_hook.py`:
  `polykybd-cloud-hook/1`).
- **poly-geo** answers `GET /v1/geo` with `{lat, lon, timezone, countryCode, regionCode}`
  from Cloudflare's lookup of the caller's IP address (`request.cf`); any field can be
  null. It stores nothing and logs neither the IP address nor the location. It allows
  10 requests per minute per IP address (`GEO_LIMITER`), and the host asks at most once
  a day, or once an hour after a failure. It replaced the plain-HTTP ip-api.com lookup
  (found on PolyKybdHost #1258, replaced in #1275). The same `github-action-polyhost` token deploys it; it needs no
  D1 permission.
- The free plan's daily limits (100,000 Worker and 100,000 Durable Object requests,
  account-wide, shared by all three Workers) are watched by polykybd-telemetry-data's `usage.yml`: it fails its run
  at 80 %, and GitHub's failed-run email is the alert.
