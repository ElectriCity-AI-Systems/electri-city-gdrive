"""Read public metadata from the official ElectriDrive repository."""
from __future__ import annotations

import json
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

_REPO = "ElectriCity-AI-Systems/electri-city-gdrive"
REPO_URL = f"https://github.com/{_REPO}"
REPO_API_URL = f"https://api.github.com/repos/{_REPO}"
MAX_RESPONSE_BYTES = 2 * 1024 * 1024


class _OfficialGitHubRedirectHandler(HTTPRedirectHandler):
    """Reject redirects away from GitHub's HTTPS API host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        parsed = urlsplit(newurl)
        if parsed.scheme != "https" or parsed.hostname != "api.github.com":
            raise URLError("GitHub returned an untrusted redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def read_official_github(request: Request, timeout: float) -> bytes:
    parsed = urlsplit(request.full_url)
    if parsed.scheme != "https" or parsed.hostname != "api.github.com":
        raise URLError("Requests require the official HTTPS GitHub API")
    opener = build_opener(_OfficialGitHubRedirectHandler())
    with opener.open(request, timeout=timeout) as response:
        body = response.read(MAX_RESPONSE_BYTES + 1)
    if len(body) > MAX_RESPONSE_BYTES:
        raise URLError("GitHub metadata was unexpectedly large")
    return body


def discussions_enabled() -> bool:
    """Check only on a feedback click. Prefer Issues when availability is unknown."""
    request = Request(REPO_API_URL, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "ElectriDrive",
    })
    try:
        metadata = json.loads(read_official_github(request, timeout=3.0))
    except (OSError, ValueError):
        return False
    return isinstance(metadata, dict) and metadata.get("has_discussions") is True
