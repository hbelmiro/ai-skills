"""Create Jira tickets via acli + Jira REST API."""

from __future__ import annotations

import argparse
import base64
import binascii
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request

_DEFAULT_PROJECT = "RHAI"
_TEAM_FIELD = "customfield_10001"
_JIRA_BASE_URL = "https://redhat.atlassian.net"
_VALID_PRIORITIES = ("Blocker", "Critical", "Major", "Normal", "Minor", "Trivial")
_VALID_TYPES = ("Task", "Story", "Bug", "Initiative")
_EMAIL_RE = re.compile(r"^\s*Email:\s*(\S+)", re.MULTILINE)
_KEYCHAIN_PREFIX = "go-keyring-base64:"


def _run(args: list[str]) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        args, capture_output=True, check=False, text=True, timeout=120
    )
    if result.returncode != 0:
        msg = (
            result.stderr.strip()
            or result.stdout.strip()
            or f"exit code {result.returncode}"
        )
        print(f"error: {args[0]}: {msg}", file=sys.stderr)
        raise SystemExit(result.returncode)
    return result


def _get_email() -> str:
    result = _run(["acli", "jira", "auth", "status"])
    match = _EMAIL_RE.search(result.stdout)
    if not match or not match.group(1):
        print("error: could not parse email from acli auth status", file=sys.stderr)
        raise SystemExit(1)
    return match.group(1)


def _get_api_token() -> str:
    result = _run(["security", "find-generic-password", "-s", "acli", "-w"])
    raw = result.stdout.strip()
    if not raw.startswith(_KEYCHAIN_PREFIX):
        print("error: unexpected token format from keychain", file=sys.stderr)
        raise SystemExit(1)
    encoded = raw[len(_KEYCHAIN_PREFIX) :]
    try:
        return base64.b64decode(encoded).decode()
    except (binascii.Error, UnicodeDecodeError):  # fmt: skip  # https://github.com/astral-sh/ruff/issues/26851
        print("error: could not decode API token", file=sys.stderr)
        raise SystemExit(1)


def _create_ticket(
    project: str,
    ticket_type: str,
    summary: str,
    description: str,
) -> str:
    result = _run(
        [
            "acli",
            "jira",
            "workitem",
            "create",
            "-p",
            project,
            "-t",
            ticket_type,
            "-s",
            summary,
            "-d",
            description,
        ]
    )
    issue_key_re = re.compile(rf"({re.escape(project)}-\d+)")
    match = issue_key_re.search(result.stdout)
    if not match:
        print(
            f"error: could not parse issue key from acli output: {result.stdout}",
            file=sys.stderr,
        )
        raise SystemExit(1)
    return match.group(1)


def _build_update_payload(
    component: str | None,
    team: str,
    priority: str | None = None,
    labels: list[str] | None = None,
) -> dict[str, object]:
    fields: dict[str, object] = {_TEAM_FIELD: team}
    if component is not None:
        fields["components"] = [{"name": component}]
    if labels:
        fields["labels"] = labels
    if priority is not None:
        fields["priority"] = {"name": priority}
    return fields


def _update_issue_fields(
    issue_key: str,
    fields: dict[str, object],
    email: str,
    token: str,
) -> None:
    url = f"{_JIRA_BASE_URL}/rest/api/3/issue/{issue_key}"
    data = json.dumps({"fields": fields}).encode()
    credentials = base64.b64encode(f"{email}:{token}".encode()).decode()
    req = urllib.request.Request(url, data=data, method="PUT")
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", f"Basic {credentials}")
    with urllib.request.urlopen(req):
        pass


def _update_issue(
    issue_key: str,
    fields: dict[str, object],
    email: str,
    token: str,
) -> None:
    try:
        _update_issue_fields(issue_key, fields, email, token)
        return
    except urllib.error.HTTPError as e:
        if e.code != 500:
            print(
                f"error: Jira API returned HTTP {e.code}: {e.reason}", file=sys.stderr
            )
            raise SystemExit(1)

    standard = {k: v for k, v in fields.items() if not k.startswith("customfield_")}
    custom = {k: v for k, v in fields.items() if k.startswith("customfield_")}
    try:
        if standard:
            _update_issue_fields(issue_key, standard, email, token)
        if custom:
            _update_issue_fields(issue_key, custom, email, token)
    except urllib.error.HTTPError as e:
        print(f"error: Jira API returned HTTP {e.code}: {e.reason}", file=sys.stderr)
        raise SystemExit(1)


def _project_key(value: str) -> str:
    normalized = value.strip().upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9]*", normalized):
        raise argparse.ArgumentTypeError(
            f"invalid project key: {value!r} (expected e.g. RHAI, RHOAIENG)"
        )
    return normalized


def _labels_list(value: str) -> list[str]:
    labels = [label.strip() for label in value.split(",") if label.strip()]
    if not labels:
        raise argparse.ArgumentTypeError("no valid labels given")
    for label in labels:
        if any(character.isspace() for character in label):
            raise argparse.ArgumentTypeError(
                f"label names must not contain whitespace: {label!r}"
            )
    return labels


def _component(value: str) -> str:
    normalized = value.strip()
    if not normalized:
        raise argparse.ArgumentTypeError("component name must not be empty")
    return normalized


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Create a Jira ticket.",
    )
    parser.add_argument("--summary", required=True)
    parser.add_argument("--description", required=True)
    parser.add_argument("--priority", default=None, choices=_VALID_PRIORITIES)
    parser.add_argument(
        "--type",
        default="Task",
        choices=_VALID_TYPES,
        dest="ticket_type",
    )
    parser.add_argument("--project", default=_DEFAULT_PROJECT, type=_project_key)
    parser.add_argument("--component", default=None, type=_component)
    parser.add_argument("--team", required=True)
    parser.add_argument(
        "--labels",
        default=None,
        type=_labels_list,
        help="Comma-separated label names",
    )
    return parser


def main() -> None:
    args = _build_parser().parse_args()

    email = _get_email()
    token = _get_api_token()

    issue_key = _create_ticket(
        args.project, args.ticket_type, args.summary, args.description
    )

    fields = _build_update_payload(
        args.component, args.team, args.priority, args.labels
    )
    _update_issue(issue_key, fields, email, token)

    print(f"✓ {issue_key}: {_JIRA_BASE_URL}/browse/{issue_key}")


if __name__ == "__main__":
    main()
