#!/usr/bin/env python3
"""Small engine self-checks; run with /usr/bin/python3 engine/test_keyswitcher.py."""

import io
import json
import tempfile
import time
from pathlib import Path
from unittest import mock

import keyswitcher


def test_tray_display_config():
    assert keyswitcher.DEFAULT_CONFIG["show_antigravity"] is True
    assert keyswitcher._coerce_config_value("show_antigravity", "false") is False
    assert keyswitcher._coerce_config_value("show_antigravity", "true") is True
    try:
        keyswitcher._coerce_config_value("show_antigravity", "maybe")
    except ValueError:
        pass
    else:
        raise AssertionError("invalid show_antigravity should be rejected")

    assert keyswitcher.DEFAULT_CONFIG["tray_display"] == "both"
    assert keyswitcher._coerce_config_value("tray_display", "Codex") == "codex"
    try:
        keyswitcher._coerce_config_value("tray_display", "ide")
    except ValueError:
        pass
    else:
        raise AssertionError("invalid tray display should be rejected")

    assert keyswitcher.DEFAULT_CONFIG["antigravity_tray_target"] == "both"
    assert keyswitcher._coerce_config_value("antigravity_tray_target", "cli") == "cli"
    assert keyswitcher._coerce_config_value("antigravity_tray_target", "IDE") == "ide"
    assert keyswitcher._coerce_config_value("antigravity_tray_target", "all") == "both"
    try:
        keyswitcher._coerce_config_value("antigravity_tray_target", "invalid")
    except ValueError:
        pass
    else:
        raise AssertionError("invalid antigravity tray target should be rejected")

    assert keyswitcher.DEFAULT_CONFIG["antigravity_tray_models"] == "both"
    assert keyswitcher._coerce_config_value("antigravity_tray_models", "Gemini") == "gemini"
    assert keyswitcher._coerce_config_value("antigravity_tray_models", "claude_gpt") == "claude_gpt"
    assert keyswitcher._coerce_config_value("antigravity_tray_models", "claude") == "claude_gpt"
    assert keyswitcher._coerce_config_value("antigravity_tray_display", "both") == "both"
    try:
        keyswitcher._coerce_config_value("antigravity_tray_models", "invalid")
    except ValueError:
        pass
    else:
        raise AssertionError("invalid antigravity tray models should be rejected")

    assert keyswitcher.DEFAULT_CONFIG["tray_slots"] == ["codex", "ag_cli_gemini", "ag_cli_claude", "ag_ide_gemini", "ag_ide_claude"]
    assert keyswitcher._coerce_config_value("tray_slots", '["ag_cli_claude", "codex"]') == ["ag_cli_claude", "codex"]
    assert keyswitcher._coerce_config_value("tray_slots", "codex,ag_cli") == ["codex", "ag_cli_gemini", "ag_cli_claude"]
    assert keyswitcher._coerce_config_value("tray_slots", ["codex", "invalid", "codex"]) == ["codex"]


def test_confirmed_secondary_reset_replaces_cached_value():
    now = 1_000
    slot = {
        "slot": 1,
        "file": "auth_1.json",
        "readable": True,
        "account_id": "account",
        "tokens": {"access_token": "test", "account_id": "account"},
    }
    cache = {
        "account": {
            "fetched_at": now - 60,
            "usage": {
                "secondary": {
                    "used_percent": 73.0,
                    "reset_at": now + 48 * 3600,
                    "window_minutes": 10080,
                },
            },
        },
    }
    raw = {
        "rate_limit": {
            "allowed": True,
            "secondary_window": {
                "used_percent": 1.0,
                "reset_at": now + 7 * 86400,
                "limit_window_seconds": 7 * 86400,
            },
        },
    }
    responses = [raw, raw]
    original_fetch = keyswitcher.fetch_usage_raw
    keyswitcher.fetch_usage_raw = lambda *_args: responses.pop(0)
    try:
        entry, _update, _failure = keyswitcher._gather_one(
            slot, "account", slot["tokens"], {}, {}, cache, now
        )
    finally:
        keyswitcher.fetch_usage_raw = original_fetch

    assert entry["usage"]["secondary"]["used_percent"] == 1.0
    assert not responses


def test_transient_zero_uses_second_response():
    now = 1_000
    slot = {
        "slot": 1,
        "file": "auth_1.json",
        "readable": True,
        "account_id": "account",
        "tokens": {"access_token": "test", "account_id": "account"},
    }
    cache = {
        "account": {
            "fetched_at": now - 60,
            "usage": {"secondary": {"used_percent": 7.0}},
        },
    }
    responses = [
        {"rate_limit": {"allowed": True, "secondary_window": {"used_percent": 0.0}}},
        {"rate_limit": {"allowed": True, "secondary_window": {"used_percent": 7.0}}},
    ]
    original_fetch = keyswitcher.fetch_usage_raw
    keyswitcher.fetch_usage_raw = lambda *_args: responses.pop(0)
    try:
        entry, _update, _failure = keyswitcher._gather_one(
            slot, "account", slot["tokens"], {}, {}, cache, now
        )
    finally:
        keyswitcher.fetch_usage_raw = original_fetch

    assert entry["usage"]["secondary"]["used_percent"] == 7.0
    assert not responses


def test_weekly_only_primary_window_is_exposed_as_secondary():
    raw = {
        "rate_limit": {
            "allowed": True,
            "primary_window": {
                "used_percent": 36.0,
                "limit_window_seconds": 7 * 86400,
                "reset_at": 2_000,
            },
            "secondary_window": None,
        },
    }

    usage = keyswitcher.normalize_usage(raw, fetched_at=1_000)

    assert usage["primary"] is None
    assert usage["secondary"]["used_percent"] == 36.0
    assert usage["secondary"]["window_minutes"] == 7 * 24 * 60


def test_transient_two_percent_uses_second_response():
    now = 1_000
    slot = {
        "slot": 1,
        "file": "auth_1.json",
        "readable": True,
        "account_id": "account",
        "tokens": {"access_token": "test", "account_id": "account"},
    }
    cache = {
        "account": {
            "fetched_at": now - 60,
            "usage": {
                "primary": {"used_percent": 52.0},
                "secondary": {"used_percent": 27.0},
            },
        },
    }
    responses = [
        {
            "rate_limit": {
                "allowed": True,
                "primary_window": {"used_percent": 2.0},
                "secondary_window": {"used_percent": 2.0},
            },
        },
        {
            "rate_limit": {
                "allowed": True,
                "primary_window": {"used_percent": 52.0},
                "secondary_window": {"used_percent": 27.0},
            },
        },
    ]
    original_fetch = keyswitcher.fetch_usage_raw
    keyswitcher.fetch_usage_raw = lambda *_args: responses.pop(0)
    try:
        entry, _update, _failure = keyswitcher._gather_one(
            slot, "account", slot["tokens"], {}, {}, cache, now
        )
    finally:
        keyswitcher.fetch_usage_raw = original_fetch

    assert entry["usage"]["primary"]["used_percent"] == 52.0
    assert entry["usage"]["secondary"]["used_percent"] == 27.0
    assert not responses


def test_run_rotate_does_not_reacquire_rotator_lock():
    lock_held = False

    @keyswitcher.contextlib.contextmanager
    def fake_lock():
        nonlocal lock_held
        assert not lock_held
        lock_held = True
        try:
            yield
        finally:
            lock_held = False

    class FakeRotator:
        @staticmethod
        def rotate(_slot, restart_app=True):
            with keyswitcher.exclusive_lock():
                pass

    original_import = keyswitcher.import_rotator
    original_read = keyswitcher.read_active_tokens
    original_lock = keyswitcher.exclusive_lock
    keyswitcher.import_rotator = lambda: FakeRotator
    keyswitcher.read_active_tokens = lambda: {"account_id": "account"}
    keyswitcher.exclusive_lock = fake_lock
    try:
        ok, _log = keyswitcher.run_rotate(1, "account", restart_app=False)
        assert ok
    finally:
        keyswitcher.import_rotator = original_import
        keyswitcher.read_active_tokens = original_read
        keyswitcher.exclusive_lock = original_lock


def test_usage_exposes_reset_count():
    def count(raw):
        return keyswitcher.normalize_usage(raw, fetched_at=1_000)["resets_available"]

    assert count({"rate_limit_reset_credits": {"available_count": 2}}) == 2
    assert count({"rate_limit_reset_credits": {"available_count": 0}}) == 0
    for value in (None, [], {}, {"available_count": "1"}, {"available_count": -1}):
        assert count({"rate_limit_reset_credits": value}) is None, value
    assert count({}) is None


def test_limits_untouched_only_when_nothing_is_used():
    def untouched(five_hours, week, applicable=0):
        def window(used, seconds):
            return None if used is None else {"used_percent": used, "limit_window_seconds": seconds}

        raw = {
            "rate_limit": {"primary_window": window(five_hours, 5 * 3600),
                           "secondary_window": window(week, 7 * 86400)},
            "rate_limit_reset_credits": {"available_count": 1,
                                         "applicable_available_count": applicable},
        }
        return keyswitcher.normalize_usage(raw, fetched_at=1_000)["limits_untouched"]

    assert untouched(0, 0) is True
    assert untouched(None, 0) is True  # weekly-only plans
    assert untouched(0, None) is True
    assert untouched(0, 27) is False  # OpenAI says "not applicable" here; the user still decides
    assert untouched(1, 0) is False
    assert untouched(None, 0.4) is False
    assert untouched(100, 93, applicable=1) is False
    assert untouched(None, None) is False  # no data is not proof that nothing is used


def _use_reset(replies, active_id="other", token="slot-token", refresh=None,
               args=("3",), state_dir=None):
    """Run `use-reset` against a fake server. Never touches the network or ~/.codex.

    replies: one per expected POST — bytes for a 200 body, or an exception to raise.
    Returns (results, requests), one result per reply (or one if no reply is expected).
    """
    requests = []
    pending = list(replies)

    def urlopen(request, **_kwargs):
        requests.append(request)
        reply = pending.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return io.BytesIO(reply)

    def no_refresh(*_args):
        raise AssertionError("this slot must not be refreshed")

    slot = {"slot": 3, "path": Path("auth_3.json"), "account_id": "acct",
            "tokens": {"access_token": token, "account_id": "acct"}}
    with tempfile.TemporaryDirectory() as tmp, \
            mock.patch.object(keyswitcher, "STATE_FILE", Path(state_dir or tmp) / "state.json"), \
            mock.patch.object(keyswitcher, "LOCK_FILE", Path(tmp) / ".lock"), \
            mock.patch.object(keyswitcher, "discover_slots", lambda: [slot]), \
            mock.patch.object(keyswitcher, "load_config", lambda: {}), \
            mock.patch.object(keyswitcher, "read_active_tokens",
                              lambda: {"access_token": "auth-json-token", "account_id": active_id}), \
            mock.patch.object(keyswitcher, "refresh_slot_tokens", refresh or no_refresh), \
            mock.patch("urllib.request.urlopen", urlopen):
        results = [keyswitcher.main(["ks", "use-reset", *args])
                   for _ in range(max(1, len(replies)))]
    assert not pending
    return results, requests


def _http_error(code):
    return keyswitcher.urllib.error.HTTPError(
        "https://example.invalid", code, "secret reason", {}, io.BytesIO(b"secret body"))


def _request_id(request):
    return json.loads(request.data)["redeem_request_id"]


def test_use_reset_sends_one_consume_request():
    [result], [request] = _use_reset([b'{"code": "reset", "windows_reset": 2}'])
    assert result == {"ok": True, "slot": 3, "code": "reset", "error": None}
    assert request.full_url == \
        "https://chatgpt.com/backend-api/wham/rate-limit-reset-credits/consume"
    assert request.get_method() == "POST"
    assert request.get_header("Authorization") == "Bearer slot-token"
    assert request.get_header("Chatgpt-account-id") == "acct"
    body = json.loads(request.data)
    assert list(body) == ["redeem_request_id"] and len(body["redeem_request_id"]) == 36


def test_use_reset_server_answers():
    for code, ok in (("already_redeemed", True), ("nothing_to_reset", False), ("no_credit", False)):
        [result], _ = _use_reset([json.dumps({"code": code}).encode()])
        assert result == {"ok": ok, "slot": 3, "code": code, "error": None}, code
    for body in (b'{"code": "something_new"}', b"{}", b"[]", b"<html>", b""):
        [result], _ = _use_reset([body])
        assert result == {"ok": False, "slot": 3, "code": None, "error": "unexpected_response"}, body


def test_use_reset_errors_do_not_leak_details():
    cases = [(_http_error(401), "auth_expired"), (_http_error(403), "auth_expired"),
             (_http_error(500), "http_500"), (TimeoutError("secret"), "network"),
             (keyswitcher.urllib.error.URLError("secret"), "network")]
    for reply, error in cases:
        [result], requests = _use_reset([reply])
        assert result == {"ok": False, "slot": 3, "code": None, "error": error}, error
        assert len(requests) == 1, "a spending request must never be retried automatically"


def test_use_reset_token_choice():
    expiring = "x." + keyswitcher.base64.urlsafe_b64encode(
        json.dumps({"exp": int(time.time()) - 10}).encode()).decode() + ".y"
    ok = b'{"code": "reset"}'
    # Active account: tokens come from auth.json and are never refreshed here.
    _, [request] = _use_reset([ok], active_id="acct", token=expiring)
    assert request.get_header("Authorization") == "Bearer auth-json-token"
    # Inactive with an expiring token: refreshed first.
    _, [request] = _use_reset([ok], token=expiring,
                              refresh=lambda *_a: {"tokens": {"access_token": "fresh"}})
    assert request.get_header("Authorization") == "Bearer fresh"

    def broken(*_args):
        raise RuntimeError("secret")

    [result], requests = _use_reset([], token=expiring, refresh=broken)
    assert result == {"ok": False, "slot": 3, "code": None, "error": "auth_expired"}
    assert not requests


def test_use_reset_rejects_bad_slots_without_a_request():
    for args in ((), ("abc",), ("99",), ("../3",)):
        [result], requests = _use_reset([], args=args)
        assert result["ok"] is False and result["error"] and not requests, args


def test_use_reset_keeps_request_id_until_a_definite_answer():
    # Lost response, then a retry: same id, so the server cannot spend a second credit.
    _, requests = _use_reset([TimeoutError(), _http_error(502), b"garbage",
                              b'{"code": "already_redeemed"}', b'{"code": "reset"}'])
    ids = [_request_id(r) for r in requests]
    assert len(set(ids[:4])) == 1
    assert ids[4] != ids[0]
    # The id survives the process: the engine is a new process on every click.
    with tempfile.TemporaryDirectory() as tmp:
        _, [first] = _use_reset([TimeoutError()], state_dir=tmp)
        _, [second] = _use_reset([b'{"code": "reset"}'], state_dir=tmp)
    assert _request_id(first) == _request_id(second)


def test_use_reset_request_id_expires():
    with tempfile.TemporaryDirectory() as tmp:
        with mock.patch("time.time", lambda: 1_000_000):
            _, [first] = _use_reset([TimeoutError()], state_dir=tmp)
        with mock.patch("time.time", lambda: 1_000_000 + 3599):
            _, [retry] = _use_reset([TimeoutError()], state_dir=tmp)
        with mock.patch("time.time", lambda: 1_000_000 + 3601):
            _, [later] = _use_reset([b'{"code": "reset"}'], state_dir=tmp)
    assert _request_id(first) == _request_id(retry)
    assert _request_id(later) != _request_id(first)


def test_install_script_leaves_the_keychain_alone():
    # It used to re-create the Antigravity token with `-A`: readable by any app, no prompt.
    # Static check: the installer replaces /Applications, so a test cannot run it.
    script = (Path(__file__).resolve().parent.parent / "install.sh").read_text()
    for forbidden in ("/usr/bin/security", "generic-password", "partition-list", "gemini"):
        assert forbidden not in script, forbidden


if __name__ == "__main__":
    test_install_script_leaves_the_keychain_alone()
    test_use_reset_request_id_expires()
    test_tray_display_config()
    test_confirmed_secondary_reset_replaces_cached_value()
    test_transient_zero_uses_second_response()
    test_weekly_only_primary_window_is_exposed_as_secondary()
    test_transient_two_percent_uses_second_response()
    test_run_rotate_does_not_reacquire_rotator_lock()
    test_usage_exposes_reset_count()
    test_limits_untouched_only_when_nothing_is_used()
    test_use_reset_sends_one_consume_request()
    test_use_reset_server_answers()
    test_use_reset_errors_do_not_leak_details()
    test_use_reset_token_choice()
    test_use_reset_rejects_bad_slots_without_a_request()
    test_use_reset_keeps_request_id_until_a_definite_answer()
    print("ok")
