import importlib.util
import json
from pathlib import Path
import sys
import types

import pytest


UTILS_PATH = (
    Path(__file__).resolve().parents[2] / "deploy" / "docker" / "utils.py"
)
sys.modules.setdefault("dns", types.SimpleNamespace(resolver=types.SimpleNamespace()))
sys.modules.setdefault("dns.resolver", types.SimpleNamespace())
sys.modules.setdefault("fastapi", types.SimpleNamespace(Request=object))
UTILS_SPEC = importlib.util.spec_from_file_location("deploy_docker_utils", UTILS_PATH)
deploy_docker_utils = importlib.util.module_from_spec(UTILS_SPEC)
assert UTILS_SPEC.loader is not None
UTILS_SPEC.loader.exec_module(deploy_docker_utils)


def make_base_config():
    return {
        "crawler": {
            "browser": {
                "kwargs": {
                    "headless": True,
                    "text_mode": True,
                },
                "extra_args": [
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                ],
            }
        }
    }


def test_default_browser_config_json_override_can_select_camoufox(monkeypatch):
    monkeypatch.setenv(
        "CRAWL4AI_DEFAULT_BROWSER_CONFIG",
        json.dumps(
            {
                "browser_runtime": "camoufox",
                "browser_type": "firefox",
                "camoufox_options": {"headless": "virtual", "geoip": True},
            }
        ),
    )

    params = deploy_docker_utils.load_default_browser_config_params(make_base_config())

    assert params["browser_runtime"] == "camoufox"
    assert params["browser_type"] == "firefox"
    assert params["camoufox_options"] == {"headless": "virtual", "geoip": True}
    assert params["extra_args"] == []


def test_default_browser_config_file_override_supports_browserconfig_envelope(
    monkeypatch, tmp_path
):
    payload = {
        "type": "BrowserConfig",
        "params": {
            "browser_runtime": "camoufox",
            "browser_type": "firefox",
            "use_persistent_context": True,
            "user_data_dir": "/app/browser-profiles/webshare-0",
            "proxy_config": {
                "server": "http://proxy.example.com:8080",
                "username": "user",
                "password": "pass",
            },
            "camoufox_options": {"headless": "virtual", "humanize": True},
        },
    }
    config_path = tmp_path / "camoufox-default-browser.json"
    config_path.write_text(json.dumps(payload))
    monkeypatch.setenv("CRAWL4AI_DEFAULT_BROWSER_CONFIG_FILE", str(config_path))

    params = deploy_docker_utils.load_default_browser_config_params(make_base_config())

    assert params["browser_runtime"] == "camoufox"
    assert params["use_persistent_context"] is True
    assert params["user_data_dir"] == "/app/browser-profiles/webshare-0"
    assert params["proxy_config"]["server"] == "http://proxy.example.com:8080"
    assert params["extra_args"] == []


def test_default_browser_config_rejects_multiple_override_sources(monkeypatch):
    monkeypatch.setenv("CRAWL4AI_DEFAULT_BROWSER_CONFIG", "{}")
    monkeypatch.setenv("CRAWL4AI_DEFAULT_BROWSER_CONFIG_FILE", "/tmp/browser.json")

    with pytest.raises(ValueError, match="Set only one"):
        deploy_docker_utils.load_default_browser_config_params(make_base_config())


def test_default_browser_config_helper_returns_browserconfig(monkeypatch):
    monkeypatch.setenv(
        "CRAWL4AI_DEFAULT_BROWSER_CONFIG",
        json.dumps(
            {
                "browser_runtime": "camoufox",
                "browser_type": "firefox",
            }
        ),
    )

    browser_config = deploy_docker_utils.get_default_browser_config(make_base_config())

    assert browser_config.browser_runtime == "camoufox"
    assert browser_config.browser_type == "firefox"


def test_request_browser_config_uses_service_default_when_request_empty(monkeypatch):
    monkeypatch.setenv(
        "CRAWL4AI_DEFAULT_BROWSER_CONFIG",
        json.dumps(
            {
                "browser_runtime": "camoufox",
                "browser_type": "firefox",
                "use_persistent_context": True,
                "user_data_dir": "/app/browser-profiles/webshare-0",
                "proxy_config": {
                    "server": "http://proxy.example.com:8080",
                    "username": "user",
                    "password": "pass",
                },
                "camoufox_options": {"headless": "virtual", "geoip": True},
            }
        ),
    )

    browser_config = deploy_docker_utils.resolve_request_browser_config(
        {},
        make_base_config(),
    )

    assert browser_config.browser_runtime == "camoufox"
    assert browser_config.browser_type == "firefox"
    assert browser_config.use_persistent_context is True
    assert browser_config.user_data_dir == "/app/browser-profiles/webshare-0"
    assert browser_config.proxy_config.server == "http://proxy.example.com:8080"


def test_request_browser_config_deep_merges_partial_override(monkeypatch):
    monkeypatch.setenv(
        "CRAWL4AI_DEFAULT_BROWSER_CONFIG",
        json.dumps(
            {
                "browser_runtime": "camoufox",
                "browser_type": "firefox",
                "proxy_config": {
                    "server": "http://proxy.example.com:8080",
                    "username": "user",
                    "password": "pass",
                },
                "camoufox_options": {
                    "headless": "virtual",
                    "geoip": True,
                    "humanize": True,
                },
            }
        ),
    )

    browser_config = deploy_docker_utils.resolve_request_browser_config(
        {
            "camoufox_options": {"humanize": False},
            "viewport_width": 1440,
            "viewport_height": 900,
        },
        make_base_config(),
    )

    assert browser_config.browser_runtime == "camoufox"
    assert browser_config.browser_type == "firefox"
    assert browser_config.proxy_config.server == "http://proxy.example.com:8080"
    assert browser_config.viewport_width == 1440
    assert browser_config.viewport_height == 900
    assert browser_config.camoufox_options == {
        "headless": "virtual",
        "geoip": True,
        "humanize": False,
    }
