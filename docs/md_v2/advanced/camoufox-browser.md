# Camoufox Runtime

## Overview

Crawl4AI now supports Camoufox as a first-class browser runtime through `BrowserConfig(browser_runtime="camoufox")`.

This keeps the normal Crawl4AI surface intact:

- `AsyncWebCrawler`
- `CrawlerRunConfig`
- extraction and markdown generation
- screenshots and waiting primitives
- session reuse
- persistent browser profiles

Camoufox support is intentionally **local-first** in v1:

- supported: dedicated local launch
- supported: persistent local context
- not supported: CDP/custom browser mode
- not supported: Camoufox remote WebSocket mode

## Installation

Install the optional Crawl4AI extra or Camoufox directly:

```bash
pip install "crawl4ai[camoufox]"
```

Or:

```bash
pip install -U camoufox[geoip]
python -m camoufox fetch
```

## Docker / Linux VPS

The default Crawl4AI Docker image still targets Playwright first. To provision Camoufox inside the container, build with the optional Camoufox runtime enabled:

```bash
docker build --build-arg INSTALL_CAMOUFOX=true -t crawl4ai:camoufox .
```

Or with Compose:

```bash
INSTALL_CAMOUFOX=true docker compose build crawl4ai
```

The Docker build will:

- install `camoufox[geoip]`
- install the Linux dependencies Camoufox calls out for Debian
- install `xvfb` for virtual-display headless mode
- run `python -m camoufox fetch` into the runtime cache used by `appuser`

For the Docker API server, you can also set a default browser profile at container startup with:

- `CRAWL4AI_DEFAULT_BROWSER_CONFIG`
- `CRAWL4AI_DEFAULT_BROWSER_CONFIG_FILE`

Those overrides accept either raw `BrowserConfig` params or a `{"type": "BrowserConfig", "params": ...}` payload.

For Linux and VPS deployments, prefer Camoufox's virtual display mode instead of plain headless mode:

```python
camoufox_options = {
    "headless": "virtual",
    "geoip": True,
    "humanize": True,
}
```

## Basic Usage

```python
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig

browser_config = BrowserConfig(
    browser_runtime="camoufox",
    browser_type="firefox",
    headless=True,
    camoufox_options={
        "geoip": True,
        "humanize": True,
    },
)

async with AsyncWebCrawler(config=browser_config) as crawler:
    result = await crawler.arun(
        "https://example.com",
        config=CrawlerRunConfig(wait_for="css:body"),
    )
    print(result.success)
    print(result.markdown[:500])
```

## Persistent Context Example

```python
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig

browser_config = BrowserConfig(
    browser_runtime="camoufox",
    browser_type="firefox",
    use_persistent_context=True,
    user_data_dir="./camoufox-profile",
    camoufox_options={
        "geoip": True,
        "humanize": True,
    },
)

async with AsyncWebCrawler(config=browser_config) as crawler:
    result = await crawler.arun(
        "https://example.com/account",
        config=CrawlerRunConfig(),
    )
    print(result.success)
```

## Identity Rules

Camoufox owns browser identity at the **browser session** level.

That means:

- use `camoufox_options` for browser fingerprint and geo settings
- use `BrowserConfig.proxy_config` for the browser proxy
- do not use per-run identity overrides with `CrawlerRunConfig`

These `CrawlerRunConfig` fields are rejected in Camoufox mode:

- `proxy_config`
- `user_agent`
- `user_agent_mode`
- `locale`
- `timezone_id`
- `geolocation`
- `override_navigator`
- `magic`

In `BrowserConfig.headers`, avoid identity-bearing headers such as:

- `User-Agent`
- `Accept-Language`
- `sec-ch-ua*`

## Residential Proxies

Camoufox works best when the proxy and browser identity are configured together at browser-launch time.

If your provider exports proxies in Webshare's `host:port:username:password` format, convert one line into `BrowserConfig.proxy_config` before you create the crawler:

```python
def parse_webshare_proxy(proxy_line: str) -> dict[str, str]:
    host, port, username, password = proxy_line.strip().split(":", 3)
    return {
        "server": f"http://{host}:{port}",
        "username": username,
        "password": password,
    }
```

Then use it like this:

```python
browser_config = BrowserConfig(
    browser_runtime="camoufox",
    browser_type="firefox",
    proxy_config=parse_webshare_proxy(proxy_line),
    camoufox_options={
        "headless": "virtual",
        "geoip": True,
        "humanize": True,
    },
)
```

Pick one residential proxy per browser session. Camoufox mode rejects per-run proxy overrides because the browser fingerprint, locale, timezone, and WebRTC state should all stay aligned with the chosen exit IP.

See `docs/examples/camoufox_proxy_example.py` for a complete environment-driven example that works on local machines and Linux containers.

For Docker deployments, you can generate the override JSON with:

```bash
python scripts/build_camoufox_browser_config.py \
  --proxy-file "../docs/Webshare residential proxies.txt" \
  --proxy-index 0 \
  --profile-dir "/app/browser-profiles/webshare-0" \
  --output deploy/docker/camoufox-default-browser.json
```

For Coolify deployments, generate a single-line payload instead:

```bash
python scripts/build_camoufox_browser_config.py \
  --proxy-file "../docs/Webshare residential proxies.txt" \
  --proxy-index 0 \
  --profile-dir "/app/browser-profiles/webshare-0" \
  --compact
```

Then set it on the service as `CRAWL4AI_DEFAULT_BROWSER_CONFIG` and use `/docker-compose.coolify.yml` as the compose entrypoint. That compose file keeps the service on a localhost-only host port by default and preserves both the Camoufox cache and `/app/browser-profiles` across redeploys.

## Compatibility Notes

- `browser_type` must be `"firefox"` when `browser_runtime="camoufox"`.
- `browser_mode` must stay `"dedicated"`.
- `enable_stealth=True` is not allowed with Camoufox.
- `UndetectedAdapter` is not allowed with Camoufox.
- Camoufox persistent contexts are the recommended way to reuse sessions and browser state.

## Recommended Starting Point

Use this as the first production-style config:

```python
browser_config = BrowserConfig(
    browser_runtime="camoufox",
    browser_type="firefox",
    use_persistent_context=True,
    user_data_dir="./camoufox-profile",
    proxy_config={
        "server": "http://proxy.example.com:8080",
        "username": "user",
        "password": "pass",
    },
    camoufox_options={
        "geoip": True,
        "humanize": True,
    },
)
```
