"""Tests for create_jira_ticket.py — Jira ticket creation."""

from __future__ import annotations

import base64
import json
import subprocess
import urllib.error
import urllib.request
from email.message import Message
from typing import Self

import create_jira_ticket as cjt
import pytest
from create_jira_ticket import (
    _DEFAULT_PROJECT,
    _JIRA_BASE_URL,
    _TEAM_FIELD,
    _VALID_PRIORITIES,
    _VALID_TYPES,
    _build_parser,
    _build_update_payload,
    _create_ticket,
    _get_api_token,
    _get_email,
    _update_issue,
    _update_issue_fields,
)

_TEST_COMPONENT = "AI Pipelines"
_TEST_TEAM = "test-team-id"
_REQUIRED_ARGS = [
    "--summary",
    "s",
    "--description",
    "d",
    "--component",
    _TEST_COMPONENT,
    "--team",
    _TEST_TEAM,
]
_REQUIRED_ARGS_WITHOUT_COMPONENT = [
    "--summary",
    "s",
    "--description",
    "d",
    "--team",
    _TEST_TEAM,
]

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _fake_run_factory(
    responses: dict[str, str] | None = None,
) -> tuple[list[list[str]], object]:
    """Return (calls_list, fake_run_fn) for monkeypatching _run.

    *responses* maps a command name (e.g. ``"acli"``, ``"security"``) to the
    stdout string the fake should return when that command is invoked.
    Unrecognised commands return empty stdout.
    """
    calls: list[list[str]] = []
    responses = responses or {}

    def fake_run(
        args: list[str],
    ) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        stdout = responses.get(args[0], "")
        return subprocess.CompletedProcess(args, 0, stdout, "")

    return calls, fake_run


def _auth_status_output(email: str) -> str:
    return (
        f"✓ Authenticated\n"
        f"  Site: redhat.atlassian.net\n"
        f"  Email: {email}\n"
        f"  Authentication Type: api_token\n"
    )


def _keychain_output(token: str) -> str:
    encoded = base64.b64encode(token.encode()).decode()
    return f"go-keyring-base64:{encoded}\n"


def _acli_create_output(key: str) -> str:
    return f"✓ Work item {key} created: https://redhat.atlassian.net/browse/{key}\n"


class _FakeHTTPResponse:
    """Minimal fake for urllib.request.urlopen return value."""

    def __init__(self, status: int = 204) -> None:
        self.status = status

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> None:
        pass


# ---------------------------------------------------------------------------
# TestGetEmail
# ---------------------------------------------------------------------------


class TestGetEmail:
    def test_parses_email(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _, fake = _fake_run_factory(
            {"acli": _auth_status_output("user@redhat.com")},
        )
        monkeypatch.setattr(cjt, "_run", fake)
        assert _get_email() == "user@redhat.com"

    def test_invokes_correct_acli_command(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        calls, fake = _fake_run_factory(
            {"acli": _auth_status_output("u@r.com")},
        )
        monkeypatch.setattr(cjt, "_run", fake)
        _get_email()
        assert calls[0] == ["acli", "jira", "auth", "status"]

    def test_exits_when_no_email_line(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _, fake = _fake_run_factory({"acli": "no email here\n"})
        monkeypatch.setattr(cjt, "_run", fake)
        with pytest.raises(SystemExit):
            _get_email()

    def test_exits_when_email_empty(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _, fake = _fake_run_factory({"acli": "  Email: \n"})
        monkeypatch.setattr(cjt, "_run", fake)
        with pytest.raises(SystemExit):
            _get_email()


# ---------------------------------------------------------------------------
# TestGetApiToken
# ---------------------------------------------------------------------------


class TestGetApiToken:
    def test_decodes_base64_token(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _, fake = _fake_run_factory(
            {"security": _keychain_output("my-secret-token")},
        )
        monkeypatch.setattr(cjt, "_run", fake)
        assert _get_api_token() == "my-secret-token"

    def test_invokes_correct_security_command(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        calls, fake = _fake_run_factory(
            {"security": _keychain_output("tok")},
        )
        monkeypatch.setattr(cjt, "_run", fake)
        _get_api_token()
        assert calls[0] == ["security", "find-generic-password", "-s", "acli", "-w"]

    def test_exits_when_no_prefix(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _, fake = _fake_run_factory({"security": "raw-token-no-prefix\n"})
        monkeypatch.setattr(cjt, "_run", fake)
        with pytest.raises(SystemExit):
            _get_api_token()

    def test_exits_on_bad_base64(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _, fake = _fake_run_factory(
            {"security": "go-keyring-base64:!!!invalid!!!\n"},
        )
        monkeypatch.setattr(cjt, "_run", fake)
        with pytest.raises(SystemExit):
            _get_api_token()


# ---------------------------------------------------------------------------
# TestCreateTicket
# ---------------------------------------------------------------------------


class TestCreateTicket:
    def test_parses_issue_key(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _, fake = _fake_run_factory(
            {"acli": _acli_create_output("RHAI-12345")},
        )
        monkeypatch.setattr(cjt, "_run", fake)
        assert _create_ticket("RHAI", "Task", "summary", "desc") == "RHAI-12345"

    def test_parses_issue_key_for_custom_project(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _, fake = _fake_run_factory(
            {"acli": _acli_create_output("RHOAIENG-7")},
        )
        monkeypatch.setattr(cjt, "_run", fake)
        assert _create_ticket("RHOAIENG", "Task", "s", "d") == "RHOAIENG-7"

    def test_passes_correct_args_to_acli(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        calls, fake = _fake_run_factory(
            {"acli": _acli_create_output("RHAI-1")},
        )
        monkeypatch.setattr(cjt, "_run", fake)
        _create_ticket("RHAI", "Bug", "my summary", "my desc")
        argv = calls[0]
        assert argv[0] == "acli"
        assert "workitem" in argv
        assert "create" in argv
        assert "-p" in argv
        assert "RHAI" in argv
        assert "-t" in argv
        assert "Bug" in argv
        assert "-s" in argv
        assert "my summary" in argv
        assert "-d" in argv
        assert "my desc" in argv

    def test_passes_custom_project_to_acli(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        calls, fake = _fake_run_factory(
            {"acli": _acli_create_output("RHOAIENG-1")},
        )
        monkeypatch.setattr(cjt, "_run", fake)
        _create_ticket("RHOAIENG", "Task", "s", "d")
        argv = calls[0]
        p_index = argv.index("-p")
        assert argv[p_index + 1] == "RHOAIENG"

    def test_exits_when_key_not_found(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _, fake = _fake_run_factory({"acli": "unexpected output\n"})
        monkeypatch.setattr(cjt, "_run", fake)
        with pytest.raises(SystemExit):
            _create_ticket("RHAI", "Task", "s", "d")


# ---------------------------------------------------------------------------
# TestBuildUpdatePayload
# ---------------------------------------------------------------------------


class TestBuildUpdatePayload:
    def test_payload_with_priority(self) -> None:
        fields = _build_update_payload(_TEST_COMPONENT, _TEST_TEAM, "Major")
        assert fields["priority"] == {"name": "Major"}
        assert fields["components"] == [{"name": _TEST_COMPONENT}]
        assert fields[_TEAM_FIELD] == _TEST_TEAM

    def test_payload_without_priority(self) -> None:
        fields = _build_update_payload(_TEST_COMPONENT, _TEST_TEAM)
        assert "priority" not in fields
        assert fields["components"] == [{"name": _TEST_COMPONENT}]
        assert fields[_TEAM_FIELD] == _TEST_TEAM

    def test_payload_without_component(self) -> None:
        fields = _build_update_payload(None, _TEST_TEAM)
        assert "components" not in fields
        assert fields[_TEAM_FIELD] == _TEST_TEAM

    def test_payload_with_labels(self) -> None:
        fields = _build_update_payload(_TEST_COMPONENT, _TEST_TEAM, labels=["tier-2"])
        assert fields["labels"] == ["tier-2"]

    def test_payload_with_multiple_labels(self) -> None:
        fields = _build_update_payload(
            _TEST_COMPONENT, _TEST_TEAM, labels=["tier-2", "spike"]
        )
        assert fields["labels"] == ["tier-2", "spike"]

    def test_payload_without_labels(self) -> None:
        fields = _build_update_payload(_TEST_COMPONENT, _TEST_TEAM, labels=None)
        assert "labels" not in fields

    def test_payload_without_component_and_labels(self) -> None:
        fields = _build_update_payload(None, _TEST_TEAM, labels=None)
        assert "components" not in fields
        assert "labels" not in fields
        assert fields[_TEAM_FIELD] == _TEST_TEAM


# ---------------------------------------------------------------------------
# TestUpdateIssueFields
# ---------------------------------------------------------------------------


class TestUpdateIssueFields:
    def test_success_on_204(self, monkeypatch: pytest.MonkeyPatch) -> None:
        requests: list[urllib.request.Request] = []

        def fake_urlopen(req: urllib.request.Request) -> _FakeHTTPResponse:
            requests.append(req)
            return _FakeHTTPResponse(204)

        monkeypatch.setattr(cjt.urllib.request, "urlopen", fake_urlopen)
        _update_issue_fields(
            "RHAI-1", {"priority": {"name": "Major"}}, "u@r.com", "tok"
        )

    def test_constructs_correct_url(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        requests: list[urllib.request.Request] = []

        def fake_urlopen(req: urllib.request.Request) -> _FakeHTTPResponse:
            requests.append(req)
            return _FakeHTTPResponse(204)

        monkeypatch.setattr(cjt.urllib.request, "urlopen", fake_urlopen)
        _update_issue_fields("RHAI-999", {}, "u@r.com", "tok")
        assert requests[0].full_url == f"{_JIRA_BASE_URL}/rest/api/3/issue/RHAI-999"

    def test_sends_put_with_json(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        requests: list[urllib.request.Request] = []

        def fake_urlopen(req: urllib.request.Request) -> _FakeHTTPResponse:
            requests.append(req)
            return _FakeHTTPResponse(204)

        monkeypatch.setattr(cjt.urllib.request, "urlopen", fake_urlopen)
        fields: dict[str, object] = {"priority": {"name": "Minor"}}
        _update_issue_fields("RHAI-1", fields, "u@r.com", "tok")
        req = requests[0]
        assert req.get_method() == "PUT"
        assert req.get_header("Content-type") == "application/json"
        assert isinstance(req.data, bytes)
        body = json.loads(req.data)
        assert body == {"fields": fields}

    def test_sends_basic_auth(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        requests: list[urllib.request.Request] = []

        def fake_urlopen(req: urllib.request.Request) -> _FakeHTTPResponse:
            requests.append(req)
            return _FakeHTTPResponse(204)

        monkeypatch.setattr(cjt.urllib.request, "urlopen", fake_urlopen)
        _update_issue_fields("RHAI-1", {}, "me@x.com", "secret")
        auth = requests[0].get_header("Authorization")
        expected = base64.b64encode(b"me@x.com:secret").decode()
        assert auth == f"Basic {expected}"

    def test_raises_on_http_error(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def fake_urlopen(req: urllib.request.Request) -> _FakeHTTPResponse:
            raise urllib.error.HTTPError(
                req.full_url,
                400,
                "Bad Request",
                Message(),
                None,
            )

        monkeypatch.setattr(cjt.urllib.request, "urlopen", fake_urlopen)
        with pytest.raises(urllib.error.HTTPError):
            _update_issue_fields("RHAI-1", {}, "u@r.com", "tok")


# ---------------------------------------------------------------------------
# TestUpdateIssue
# ---------------------------------------------------------------------------


class TestUpdateIssue:
    def test_single_call_success(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        call_count = 0

        def fake_update(
            issue_key: str,
            fields: dict[str, object],
            email: str,
            token: str,
        ) -> None:
            nonlocal call_count
            call_count += 1

        monkeypatch.setattr(cjt, "_update_issue_fields", fake_update)
        payload = _build_update_payload(_TEST_COMPONENT, _TEST_TEAM, "Major")
        _update_issue("RHAI-1", payload, "u@r.com", "tok")
        assert call_count == 1

    def test_retries_on_500(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        calls: list[dict[str, object]] = []
        first_call = True

        def fake_update(
            issue_key: str,
            fields: dict[str, object],
            email: str,
            token: str,
        ) -> None:
            nonlocal first_call
            calls.append(fields)
            if first_call:
                first_call = False
                raise urllib.error.HTTPError(
                    "url",
                    500,
                    "Server Error",
                    Message(),
                    None,
                )

        monkeypatch.setattr(cjt, "_update_issue_fields", fake_update)
        payload = _build_update_payload(_TEST_COMPONENT, _TEST_TEAM, "Major")
        _update_issue("RHAI-1", payload, "u@r.com", "tok")
        assert len(calls) == 3

    def test_split_separates_standard_from_custom_fields(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        calls: list[dict[str, object]] = []
        first_call = True

        def fake_update(
            issue_key: str,
            fields: dict[str, object],
            email: str,
            token: str,
        ) -> None:
            nonlocal first_call
            calls.append(dict(fields))
            if first_call:
                first_call = False
                raise urllib.error.HTTPError(
                    "url",
                    500,
                    "Server Error",
                    Message(),
                    None,
                )

        monkeypatch.setattr(cjt, "_update_issue_fields", fake_update)
        fields = _build_update_payload(_TEST_COMPONENT, _TEST_TEAM, "Major")
        _update_issue("RHAI-1", fields, "u@r.com", "tok")
        standard_call = calls[1]
        custom_call = calls[2]
        assert "priority" in standard_call
        assert "components" in standard_call
        assert not any(k.startswith("customfield_") for k in standard_call)
        assert all(k.startswith("customfield_") for k in custom_call)
        assert _TEAM_FIELD in custom_call

    def test_exits_when_second_split_call_fails(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        call_count = 0

        def fake_update(
            issue_key: str,
            fields: dict[str, object],
            email: str,
            token: str,
        ) -> None:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise urllib.error.HTTPError(
                    "url",
                    500,
                    "Server Error",
                    Message(),
                    None,
                )
            if call_count == 3:
                raise urllib.error.HTTPError(
                    "url",
                    500,
                    "Server Error",
                    Message(),
                    None,
                )

        monkeypatch.setattr(cjt, "_update_issue_fields", fake_update)
        fields = _build_update_payload(_TEST_COMPONENT, _TEST_TEAM, "Major")
        with pytest.raises(SystemExit):
            _update_issue("RHAI-1", fields, "u@r.com", "tok")

    def test_exits_on_non_500(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def fake_update(
            issue_key: str,
            fields: dict[str, object],
            email: str,
            token: str,
        ) -> None:
            raise urllib.error.HTTPError(
                "url",
                403,
                "Forbidden",
                Message(),
                None,
            )

        monkeypatch.setattr(cjt, "_update_issue_fields", fake_update)
        payload = _build_update_payload(_TEST_COMPONENT, _TEST_TEAM, "Major")
        with pytest.raises(SystemExit):
            _update_issue("RHAI-1", payload, "u@r.com", "tok")

    def test_exits_when_split_calls_also_fail(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def fake_update(
            issue_key: str,
            fields: dict[str, object],
            email: str,
            token: str,
        ) -> None:
            raise urllib.error.HTTPError(
                "url",
                500,
                "Server Error",
                Message(),
                None,
            )

        monkeypatch.setattr(cjt, "_update_issue_fields", fake_update)
        payload = _build_update_payload(_TEST_COMPONENT, _TEST_TEAM, "Major")
        with pytest.raises(SystemExit):
            _update_issue("RHAI-1", payload, "u@r.com", "tok")


# ---------------------------------------------------------------------------
# TestBuildParser
# ---------------------------------------------------------------------------


class TestBuildParser:
    def test_requires_summary(self) -> None:
        with pytest.raises(SystemExit):
            _build_parser().parse_args(
                ["--description", "d", "--priority", "Major"],
            )

    def test_requires_description(self) -> None:
        with pytest.raises(SystemExit):
            _build_parser().parse_args(
                ["--summary", "s", "--priority", "Major"],
            )

    def test_priority_is_optional(self) -> None:
        args = _build_parser().parse_args(
            [*_REQUIRED_ARGS],
        )
        assert args.priority is None

    def test_type_is_optional_with_default(self) -> None:
        args = _build_parser().parse_args(
            [*_REQUIRED_ARGS],
        )
        assert args.ticket_type == "Task"

    def test_project_is_optional_with_default(self) -> None:
        args = _build_parser().parse_args(
            [*_REQUIRED_ARGS],
        )
        assert args.project == _DEFAULT_PROJECT

    def test_project_value_preserved(self) -> None:
        args = _build_parser().parse_args(
            [*_REQUIRED_ARGS, "--project", "RHOAIENG"],
        )
        assert args.project == "RHOAIENG"

    def test_component_is_optional(self) -> None:
        args = _build_parser().parse_args(
            [*_REQUIRED_ARGS_WITHOUT_COMPONENT],
        )
        assert args.component is None

    def test_component_value_preserved(self) -> None:
        args = _build_parser().parse_args(
            [
                "--summary",
                "s",
                "--description",
                "d",
                "--component",
                "My Comp",
                "--team",
                "team-id",
            ],
        )
        assert args.component == "My Comp"

    def test_requires_team(self) -> None:
        args = [
            "--summary",
            "s",
            "--description",
            "d",
            "--component",
            _TEST_COMPONENT,
        ]
        with pytest.raises(SystemExit):
            _build_parser().parse_args(args)

    def test_team_value_preserved(self) -> None:
        args = _build_parser().parse_args(
            [
                "--summary",
                "s",
                "--description",
                "d",
                "--component",
                "My Comp",
                "--team",
                "team-id",
            ],
        )
        assert args.team == "team-id"

    def test_component_whitespace_stripped(self) -> None:
        args = _build_parser().parse_args(
            [
                "--summary",
                "s",
                "--description",
                "d",
                "--component",
                "  AI Pipelines  ",
                "--team",
                _TEST_TEAM,
            ],
        )
        assert args.component == "AI Pipelines"

    def test_labels_optional_with_default_none(self) -> None:
        args = _build_parser().parse_args(
            [*_REQUIRED_ARGS],
        )
        assert args.labels is None

    def test_single_label_parsed_to_list(self) -> None:
        args = _build_parser().parse_args(
            [*_REQUIRED_ARGS, "--labels", "tier-2"],
        )
        assert args.labels == ["tier-2"]

    def test_multiple_labels_split_on_comma(self) -> None:
        args = _build_parser().parse_args(
            [*_REQUIRED_ARGS, "--labels", "tier-2,spike"],
        )
        assert args.labels == ["tier-2", "spike"]

    def test_labels_whitespace_stripped(self) -> None:
        args = _build_parser().parse_args(
            [*_REQUIRED_ARGS, "--labels", " tier-2 , spike "],
        )
        assert args.labels == ["tier-2", "spike"]

    def test_empty_component_rejected(self) -> None:
        with pytest.raises(SystemExit):
            _build_parser().parse_args(
                [
                    "--summary",
                    "s",
                    "--description",
                    "d",
                    "--component",
                    "  ",
                    "--team",
                    _TEST_TEAM,
                ],
            )

    def test_empty_labels_rejected(self) -> None:
        with pytest.raises(SystemExit):
            _build_parser().parse_args(
                [*_REQUIRED_ARGS, "--labels", " , "],
            )

    @pytest.mark.parametrize("bad", ["tier 2", "a\tb", "x\ny", "a\u00a0b"])
    def test_labels_with_internal_whitespace_rejected(self, bad: str) -> None:
        with pytest.raises(SystemExit):
            _build_parser().parse_args(
                [*_REQUIRED_ARGS, "--labels", bad],
            )

    def test_labels_empty_segments_filtered(self) -> None:
        args = _build_parser().parse_args(
            [*_REQUIRED_ARGS, "--labels", "tier-2,,"],
        )
        assert args.labels == ["tier-2"]

    def test_project_uppercased(self) -> None:
        args = _build_parser().parse_args(
            [*_REQUIRED_ARGS, "--project", "rhai"],
        )
        assert args.project == "RHAI"

    def test_project_strips_whitespace(self) -> None:
        args = _build_parser().parse_args(
            [*_REQUIRED_ARGS, "--project", " rhai "],
        )
        assert args.project == "RHAI"

    @pytest.mark.parametrize("good", ["A", "RHAI2", "RHOAIENG"])
    def test_accepts_valid_project_key_formats(self, good: str) -> None:
        args = _build_parser().parse_args(
            [*_REQUIRED_ARGS, "--project", good],
        )
        assert args.project == good

    @pytest.mark.parametrize("bad", ["", "  ", "1X", "RH-AI", "rh ai"])
    def test_rejects_invalid_project(self, bad: str) -> None:
        with pytest.raises(SystemExit):
            _build_parser().parse_args(
                [*_REQUIRED_ARGS, "--project", bad],
            )

    def test_sprint_arg_rejected(self) -> None:
        with pytest.raises(SystemExit):
            _build_parser().parse_args(
                [
                    *_REQUIRED_ARGS,
                    "--sprint",
                    "autodetect",
                ],
            )

    @pytest.mark.parametrize("priority", _VALID_PRIORITIES)
    def test_accepts_valid_priorities(self, priority: str) -> None:
        args = _build_parser().parse_args(
            [
                *_REQUIRED_ARGS,
                "--priority",
                priority,
            ],
        )
        assert args.priority == priority

    @pytest.mark.parametrize("ticket_type", _VALID_TYPES)
    def test_accepts_valid_types(self, ticket_type: str) -> None:
        args = _build_parser().parse_args(
            [
                *_REQUIRED_ARGS,
                "--type",
                ticket_type,
            ],
        )
        assert args.ticket_type == ticket_type

    @pytest.mark.parametrize("bad", ["Low", "High", "None", ""])
    def test_rejects_invalid_priority(self, bad: str) -> None:
        with pytest.raises(SystemExit):
            _build_parser().parse_args(
                [
                    *_REQUIRED_ARGS,
                    "--priority",
                    bad,
                ],
            )

    @pytest.mark.parametrize("bad", ["Epic", "Subtask", "Feature", ""])
    def test_rejects_invalid_type(self, bad: str) -> None:
        with pytest.raises(SystemExit):
            _build_parser().parse_args(
                [
                    *_REQUIRED_ARGS,
                    "--type",
                    bad,
                ],
            )


# ---------------------------------------------------------------------------
# TestMain
# ---------------------------------------------------------------------------


class TestMain:
    def _patch_all(
        self,
        monkeypatch: pytest.MonkeyPatch,
        *,
        priority: str | None = "Major",
        ticket_type: str | None = "Task",
        project: str | None = None,
        component: str | None = None,
        labels: str | None = None,
        omit_component: bool = False,
    ) -> dict[str, list[object]]:
        log: dict[str, list[object]] = {
            "email": [],
            "token": [],
            "create": [],
            "update": [],
        }

        monkeypatch.setattr(
            cjt, "_get_email", lambda: (log["email"].append(1), "u@r.com")[1]
        )
        monkeypatch.setattr(
            cjt, "_get_api_token", lambda: (log["token"].append(1), "tok")[1]
        )
        monkeypatch.setattr(
            cjt,
            "_create_ticket",
            lambda p, t, s, d: (log["create"].append((p, t, s, d)), "RHAI-1")[1],
        )
        monkeypatch.setattr(
            cjt,
            "_update_issue",
            lambda k, p, e, t: log["update"].append((k, p, e, t)),
        )

        argv = [
            "--summary",
            "sum",
            "--description",
            "desc",
            "--team",
            _TEST_TEAM,
        ]
        if omit_component:
            component = None
        elif component is None:
            component = _TEST_COMPONENT
        if component is not None:
            argv.extend(["--component", component])
        if labels:
            argv.extend(["--labels", labels])
        if priority:
            argv.extend(["--priority", priority])
        if ticket_type:
            argv.extend(["--type", ticket_type])
        if project:
            argv.extend(["--project", project])
        monkeypatch.setattr("sys.argv", ["create_jira_ticket.py", *argv])
        return log

    def test_full_flow_defaults(
        self,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        log = self._patch_all(monkeypatch, priority=None, ticket_type=None)
        from create_jira_ticket import main

        main()
        assert log["email"]
        assert log["token"]
        assert log["create"] == [(_DEFAULT_PROJECT, "Task", "sum", "desc")]
        assert log["update"]
        update_args = log["update"][0]
        assert isinstance(update_args, tuple)
        assert update_args[0] == "RHAI-1"
        assert update_args[2] == "u@r.com"
        assert update_args[3] == "tok"
        fields = update_args[1]
        assert isinstance(fields, dict)
        assert fields["components"] == [{"name": _TEST_COMPONENT}]
        assert fields[_TEAM_FIELD] == _TEST_TEAM
        out = capsys.readouterr().out
        assert "RHAI-1" in out

    def test_full_flow_custom_project_and_type(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        log = self._patch_all(monkeypatch, ticket_type="Bug", project="RHOAIENG")
        from create_jira_ticket import main

        main()
        assert log["create"] == [("RHOAIENG", "Bug", "sum", "desc")]

    def test_full_flow_without_priority(
        self,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        log = self._patch_all(monkeypatch, priority=None)
        from create_jira_ticket import main

        main()
        assert log["create"] == [("RHAI", "Task", "sum", "desc")]
        update_args = log["update"][0]
        assert isinstance(update_args, tuple)
        assert update_args[0] == "RHAI-1"
        fields = update_args[1]
        assert isinstance(fields, dict)
        assert "priority" not in fields
        out = capsys.readouterr().out
        assert "RHAI-1" in out

    def test_full_flow_custom_component_reaches_update_payload(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        log = self._patch_all(monkeypatch, component="Other Component")
        from create_jira_ticket import main

        main()
        update_args = log["update"][0]
        assert isinstance(update_args, tuple)
        fields = update_args[1]
        assert isinstance(fields, dict)
        assert fields["components"] == [{"name": "Other Component"}]

    def test_full_flow_priority_reaches_update_payload(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        log = self._patch_all(monkeypatch, priority="Major")
        from create_jira_ticket import main

        main()
        update_args = log["update"][0]
        assert isinstance(update_args, tuple)
        fields = update_args[1]
        assert isinstance(fields, dict)
        assert fields["priority"] == {"name": "Major"}

    def test_full_flow_without_component(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        log = self._patch_all(monkeypatch, priority=None, omit_component=True)
        from create_jira_ticket import main

        main()
        update_args = log["update"][0]
        assert isinstance(update_args, tuple)
        fields = update_args[1]
        assert isinstance(fields, dict)
        assert "components" not in fields
        assert fields[_TEAM_FIELD] == _TEST_TEAM

    def test_full_flow_labels_reach_update_payload(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        log = self._patch_all(monkeypatch, priority=None, labels="tier-2")
        from create_jira_ticket import main

        main()
        update_args = log["update"][0]
        assert isinstance(update_args, tuple)
        fields = update_args[1]
        assert isinstance(fields, dict)
        assert fields["labels"] == ["tier-2"]

    def test_full_flow_agent_og_presets(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        log = self._patch_all(
            monkeypatch,
            priority=None,
            ticket_type="Initiative",
            project="RHAISTRAT",
            labels="tier-2",
            omit_component=True,
        )
        from create_jira_ticket import main

        main()
        assert log["create"] == [("RHAISTRAT", "Initiative", "sum", "desc")]
        update_args = log["update"][0]
        assert isinstance(update_args, tuple)
        fields = update_args[1]
        assert isinstance(fields, dict)
        assert "components" not in fields
        assert fields[_TEAM_FIELD] == _TEST_TEAM
        assert fields["labels"] == ["tier-2"]

    def test_full_flow_multiple_labels_reach_update_payload(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        log = self._patch_all(monkeypatch, priority=None, labels="tier-2,spike")
        from create_jira_ticket import main

        main()
        update_args = log["update"][0]
        assert isinstance(update_args, tuple)
        fields = update_args[1]
        assert isinstance(fields, dict)
        assert fields["labels"] == ["tier-2", "spike"]

    def test_email_failure_exits_early(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def fail_email() -> str:
            raise SystemExit(1)

        monkeypatch.setattr(cjt, "_get_email", fail_email)
        monkeypatch.setattr(
            "sys.argv",
            [
                "create_jira_ticket.py",
                *_REQUIRED_ARGS,
                "--priority",
                "Major",
            ],
        )
        with pytest.raises(SystemExit):
            from create_jira_ticket import main

            main()
