# dj-skills REST API tester — how to use & troubleshoot

`tools/skill_api_client.py` — a standalone Python script that exercises the `dj-skills` REST
endpoints (`/api/skills/`) over HTTP from the DEV host or any machine on the LAN.

## Prerequisites
1. A Django project with `dj-skills` v0.2.0+ installed, `rest_framework` + `dj_skills` in
   `INSTALLED_APPS`, the `REST_FRAMEWORK` auth block set, and
   `path("api/", include("dj_skills.urls"))` wired up — and the server running.
2. A user account to authenticate as (e.g. the project's superuser).
3. `requests` on the machine running the tester: `python -m pip install requests`.
4. To reach it from another host, the server must listen on `0.0.0.0` and the IP/hostname in
   `--base-url` must be in the project's `ALLOWED_HOSTS` (matters when `DEBUG=false`).

## Authentication (pick one)
- HTTP Basic (default): `--username USER --password PASS`, or env `SKILL_API_USER`/`SKILL_API_PASS`.
- DRF token: `--token TOKEN`, or env `SKILL_API_TOKEN` (only if the project enabled token auth).

Basic auth sends base64 credentials — readable over plain HTTP. Fine on a private LAN; put it
behind TLS before it leaves the LAN.

## Connection args
- `--base-url`  scheme://host:port (env SKILL_API_URL; default http://127.0.0.1:8000)
- `--prefix`    URL prefix the app is included under (env SKILL_API_PREFIX; default /api)
- `--timeout`   per-request seconds (default 10)
- `--insecure`  skip TLS verification (https with a self-signed cert)
- `--verbose/-v`  print request headers (Authorization masked)

## Subcommands
- list
- create --name NAME [--description TEXT]
- get --id N
- update --id N [--name NAME] [--description TEXT]
- delete --id N
- smoke   (create -> retrieve -> update -> delete, plus an unauthenticated-rejected check;
           prints PASS/FAIL per step, exits non-zero on failure, self-cleaning)

## Examples
Set credentials once as env vars, then the commands stay clean:

    export SKILL_API_URL=http://127.0.0.1:8000
    export SKILL_API_USER=<your admin username>
    export SKILL_API_PASS=<your admin password>

    python tools/skill_api_client.py smoke
    python tools/skill_api_client.py create --name "Python" --description "backend"
    python tools/skill_api_client.py list
    python tools/skill_api_client.py update --id 1 --description "backend + APIs"
    python tools/skill_api_client.py delete --id 1

From another LAN host, point --base-url at the server's IP/port (and add that IP to ALLOWED_HOSTS):

    python tools/skill_api_client.py --base-url http://192.168.1.203:8000 smoke

## Troubleshooting
| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Connection refused | server down, wrong port, or not reachable | from another host the server must bind 0.0.0.0; check firewall |
| Timed out | wrong host or blocked route | check --base-url; try `curl -v` to the same URL |
| 401 Unauthorized | missing/wrong credentials | set --username/--password (or env); verify the account |
| 403 Forbidden | authenticated but not permitted | with a browser session this is usually CSRF — the tester uses Basic auth and avoids it |
| 400 DisallowedHost | host/IP not in ALLOWED_HOSTS (DEBUG=false) | add it to ALLOWED_HOSTS and restart |
| 400 on create | validation failed (missing name) | pass --name; read the JSON body printed |
| 404 on get/update/delete | id isn't yours or doesn't exist | queryset is scoped to your user; another user's skill reads as 404 |
| Missing 'requests' | not installed here | python -m pip install requests |
| CERTIFICATE_VERIFY_FAILED | https self-signed cert | add --insecure, or trust the cert |

Tip: add -v to any command to see the exact URL and headers (Authorization masked).
