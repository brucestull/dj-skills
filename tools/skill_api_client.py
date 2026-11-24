#!/usr/bin/env python3
"""
skill_api_client.py — exercise the dj-skills REST API over HTTP.

A standalone tester for the /api/skills/ endpoints exposed by the dj-skills
Django app. Run it from the DEV host or any machine on the LAN.

Only dependency: requests  (python -m pip install requests  /  uv pip install requests)

The API requires an authenticated user. Pick ONE auth mode:
  * HTTP Basic:  --username USER --password PASS
                 (or env SKILL_API_USER / SKILL_API_PASS)
  * DRF token:   --token TOKEN
                 (or env SKILL_API_TOKEN)

Connection:
  --base-url URL   scheme://host:port of the running project
                   (or env SKILL_API_URL; default http://127.0.0.1:8000)
  --prefix PATH    URL prefix the app is included under (default /api)

Subcommands: list | create | get | update | delete | smoke
"""

from __future__ import annotations

import argparse
import json
import os
import sys

try:
    import requests
except ImportError:
    sys.exit(
        "Missing dependency 'requests'.\n"
        "  python -m pip install requests\n"
        "  (uv): uv pip install requests"
    )


def make_session(args):
    session = requests.Session()
    session.headers["Accept"] = "application/json"
    if args.token:
        session.headers["Authorization"] = f"Token {args.token}"
    elif args.username:
        session.auth = (args.username, args.password or "")
    else:
        sys.exit(
            "No credentials. Pass --username/--password or --token "
            "(or set SKILL_API_USER/SKILL_API_PASS or SKILL_API_TOKEN)."
        )
    if args.insecure:
        session.verify = False
        try:
            requests.packages.urllib3.disable_warnings()  # type: ignore[attr-defined]
        except Exception:
            pass
    return session


def endpoint(args, suffix=""):
    base = args.base_url.rstrip("/")
    prefix = "/" + args.prefix.strip("/")
    return f"{base}{prefix}/skills/{suffix}"


def show(resp, verbose):
    print(f"{resp.request.method} {resp.url} -> {resp.status_code}")
    if verbose:
        for k, v in resp.request.headers.items():
            if k.lower() == "authorization":
                v = v.split(" ")[0] + " ****"
            print(f"  > {k}: {v}")
    body = resp.text.strip()
    if body:
        try:
            print(json.dumps(resp.json(), indent=2))
        except ValueError:
            print(body[:2000])


def cmd_list(args, session):
    r = session.get(endpoint(args), timeout=args.timeout)
    show(r, args.verbose)
    return r.ok


def cmd_create(args, session):
    payload = {"name": args.name, "description": args.description or ""}
    r = session.post(endpoint(args), json=payload, timeout=args.timeout)
    show(r, args.verbose)
    return r.ok


def cmd_get(args, session):
    r = session.get(endpoint(args, f"{args.id}/"), timeout=args.timeout)
    show(r, args.verbose)
    return r.ok


def cmd_update(args, session):
    payload = {}
    if args.name is not None:
        payload["name"] = args.name
    if args.description is not None:
        payload["description"] = args.description
    if not payload:
        sys.exit("update needs at least --name or --description")
    r = session.patch(endpoint(args, f"{args.id}/"), json=payload, timeout=args.timeout)
    show(r, args.verbose)
    return r.ok


def cmd_delete(args, session):
    r = session.delete(endpoint(args, f"{args.id}/"), timeout=args.timeout)
    show(r, args.verbose)
    return r.ok


def cmd_smoke(args, session):
    """Full CRUD cycle; prints PASS/FAIL per step, exits non-zero on any failure."""
    results = []

    def check(label, condition):
        results.append(bool(condition))
        print(f"  [{'PASS' if condition else 'FAIL'}] {label}")

    print("== smoke test ==")

    anon = requests.get(
        endpoint(args), timeout=args.timeout, verify=not args.insecure
    )
    check(
        f"unauthenticated request is rejected (got {anon.status_code})",
        anon.status_code in (401, 403),
    )

    r = session.get(endpoint(args), timeout=args.timeout)
    check(f"authenticated list works (got {r.status_code})", r.ok)

    r = session.post(
        endpoint(args),
        json={"name": "smoke-test skill", "description": "created by skill_api_client"},
        timeout=args.timeout,
    )
    check(f"create returns 201 (got {r.status_code})", r.status_code == 201)
    new_id = r.json().get("id") if r.ok else None

    if new_id is None:
        check("obtained new id for follow-up steps", False)
    else:
        r = session.get(endpoint(args, f"{new_id}/"), timeout=args.timeout)
        check(f"retrieve the new skill (got {r.status_code})", r.ok)

        r = session.patch(
            endpoint(args, f"{new_id}/"),
            json={"description": "updated by smoke"},
            timeout=args.timeout,
        )
        check(
            f"patch updates description (got {r.status_code})",
            r.ok and r.json().get("description") == "updated by smoke",
        )

        r = session.delete(endpoint(args, f"{new_id}/"), timeout=args.timeout)
        check(f"delete returns 204 (got {r.status_code})", r.status_code == 204)

        r = session.get(endpoint(args, f"{new_id}/"), timeout=args.timeout)
        check(f"deleted skill is now 404 (got {r.status_code})", r.status_code == 404)

    passed = sum(results)
    print(f"\n{passed}/{len(results)} checks passed")
    return passed == len(results)


COMMANDS = {
    "list": cmd_list,
    "create": cmd_create,
    "get": cmd_get,
    "update": cmd_update,
    "delete": cmd_delete,
    "smoke": cmd_smoke,
}


def build_parser():
    p = argparse.ArgumentParser(
        description="Exercise the dj-skills REST API over HTTP.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument(
        "--base-url",
        default=os.environ.get("SKILL_API_URL", "http://127.0.0.1:8000"),
        help="scheme://host:port of the running project (env SKILL_API_URL)",
    )
    p.add_argument(
        "--prefix",
        default=os.environ.get("SKILL_API_PREFIX", "/api"),
        help="URL prefix the app is included under (env SKILL_API_PREFIX)",
    )
    p.add_argument(
        "--username",
        default=os.environ.get("SKILL_API_USER"),
        help="HTTP Basic username (env SKILL_API_USER)",
    )
    p.add_argument(
        "--password",
        default=os.environ.get("SKILL_API_PASS"),
        help="HTTP Basic password (env SKILL_API_PASS)",
    )
    p.add_argument(
        "--token",
        default=os.environ.get("SKILL_API_TOKEN"),
        help="DRF token, used instead of basic auth (env SKILL_API_TOKEN)",
    )
    p.add_argument("--timeout", type=float, default=10.0, help="per-request timeout (s)")
    p.add_argument(
        "--insecure", action="store_true", help="skip TLS verification (https only)"
    )
    p.add_argument("--verbose", "-v", action="store_true", help="print request headers")

    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="list your skills (GET)")

    c = sub.add_parser("create", help="create a skill (POST)")
    c.add_argument("--name", required=True)
    c.add_argument("--description", default="")

    g = sub.add_parser("get", help="retrieve one skill (GET)")
    g.add_argument("--id", required=True)

    u = sub.add_parser("update", help="update a skill (PATCH)")
    u.add_argument("--id", required=True)
    u.add_argument("--name")
    u.add_argument("--description")

    d = sub.add_parser("delete", help="delete a skill (DELETE)")
    d.add_argument("--id", required=True)

    sub.add_parser("smoke", help="run a full create->get->update->delete cycle")
    return p


def main():
    args = build_parser().parse_args()
    session = make_session(args)
    try:
        ok = COMMANDS[args.command](args, session)
    except requests.exceptions.ConnectionError as e:
        sys.exit(
            f"Connection error: could not reach {args.base_url}. "
            f"Is the server up and reachable from here?\n{e}"
        )
    except requests.exceptions.Timeout:
        sys.exit(f"Timed out after {args.timeout}s talking to {args.base_url}.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
