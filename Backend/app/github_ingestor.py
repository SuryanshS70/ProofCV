"""
github_ingestor.py
------------------
Fetches public repository data from the GitHub API and formats each repo
as a raw_input dict ready for normalize_to_evidence().

This file does not:
  - call normalize_to_evidence()
  - write to a database
  - perform matching or CV logic

Usage:
    python github_ingestor.py <github_username>

    # With a token (recommended — avoids 60 req/hr rate limit):
    GITHUB_TOKEN=ghp_xxx python github_ingestor.py <github_username>

GitHub API used:
    GET /users/{username}/repos
    GET /repos/{username}/{repo}/languages
    GET /repos/{username}/{repo}/commits?per_page=1   (commit count via Link header)
    GET /repos/{username}/{repo}/readme               (README content)
"""

from __future__ import annotations

import os
import sys
import json
import base64
import logging
import time
from typing import Any
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

GITHUB_API_BASE = "https://api.github.com"

# Public unauthenticated limit: 60 req/hr. With a token: 5000 req/hr.
# Set via environment variable GITHUB_TOKEN.
_TOKEN = os.environ.get("GITHUB_TOKEN", "")

# Max repos to fetch per user (GitHub API max per page is 100).
MAX_REPOS = 100

# Delay between per-repo detail requests to avoid hammering the API.
REQUEST_DELAY_SECONDS = 0.25


# ---------------------------------------------------------------------------
# HTTP helper
# ---------------------------------------------------------------------------

def _get(path: str) -> dict | list | None:
    """
    Make a GET request to the GitHub API.
    Returns parsed JSON, or None if the resource is not found (404).
    Raises RuntimeError on rate limit or other non-recoverable errors.
    """
    url = f"{GITHUB_API_BASE}{path}"
    headers = {
        "Accept":     "application/vnd.github+json",
        "User-Agent": "ProofCV-Ingestor/1.0",
    }
    if _TOKEN:
        headers["Authorization"] = f"Bearer {_TOKEN}"

    req = Request(url, headers=headers)
    try:
        with urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode())
    except HTTPError as e:
        if e.code == 404:
            return None
        if e.code == 403:
            raise RuntimeError(
                "GitHub API rate limit hit or access denied. "
                "Set GITHUB_TOKEN environment variable to increase your limit."
            ) from e
        raise RuntimeError(f"GitHub API error {e.code} for {url}: {e.reason}") from e
    except URLError as e:
        raise RuntimeError(f"Network error reaching GitHub API: {e.reason}") from e


def _get_with_link_header(path: str) -> tuple[dict | list | None, dict[str, str]]:
    """
    Like _get() but also returns parsed Link headers.
    Used to extract total commit count from paginated responses.
    """
    url = f"{GITHUB_API_BASE}{path}"
    headers = {
        "Accept":     "application/vnd.github+json",
        "User-Agent": "ProofCV-Ingestor/1.0",
    }
    if _TOKEN:
        headers["Authorization"] = f"Bearer {_TOKEN}"

    req = Request(url, headers=headers)
    try:
        with urlopen(req, timeout=10) as resp:
            body        = json.loads(resp.read().decode())
            link_header = resp.headers.get("Link", "")
            return body, _parse_link_header(link_header)
    except HTTPError as e:
        if e.code == 404:
            return None, {}
        if e.code == 409:
            # Empty repository — no commits yet
            return None, {}
        raise RuntimeError(f"GitHub API error {e.code}: {e.reason}") from e
    except URLError as e:
        raise RuntimeError(f"Network error: {e.reason}") from e


def _parse_link_header(header: str) -> dict[str, str]:
    """
    Parse a GitHub Link header into a dict of {rel: url}.
    Example input:
        '<https://api.github.com/...&page=4>; rel="last"'
    Returns:
        {"last": "https://api.github.com/...&page=4"}
    """
    links: dict[str, str] = {}
    if not header:
        return links
    for part in header.split(","):
        part = part.strip()
        if not part:
            continue
        sections = part.split(";")
        if len(sections) < 2:
            continue
        url = sections[0].strip().strip("<>")
        rel = sections[1].strip()
        if rel.startswith('rel="') and rel.endswith('"'):
            rel_name = rel[5:-1]
            links[rel_name] = url
    return links


# ---------------------------------------------------------------------------
# Per-repo detail fetchers
# ---------------------------------------------------------------------------

def _fetch_languages(username: str, repo_name: str) -> list[str]:
    """
    Returns a list of language names used in the repo, ordered by bytes descending.
    Returns [] if the endpoint is unavailable.
    """
    data = _get(f"/repos/{username}/{repo_name}/languages")
    if not data or not isinstance(data, dict):
        return []
    # Sort by bytes descending; return names only
    return [lang for lang, _ in sorted(data.items(), key=lambda x: x[1], reverse=True)]


def _fetch_readme(username: str, repo_name: str) -> str | None:
    """
    Fetches and decodes the repository README.
    Returns the decoded text, or None if no README exists.
    """
    data = _get(f"/repos/{username}/{repo_name}/readme")
    if not data or not isinstance(data, dict):
        return None
    encoded = data.get("content", "")
    if not encoded:
        return None
    try:
        # GitHub returns README content as base64 with newlines
        return base64.b64decode(encoded.replace("\n", "")).decode("utf-8", errors="replace")
    except Exception:
        return None


def _fetch_commit_count(username: str, repo_name: str) -> int | None:
    """
    Estimates total commit count using the pagination trick:
    request the first page with per_page=1 and read the last page number
    from the Link header. Falls back to None if not determinable
    (e.g. empty repos, repos with no commit history accessible).
    """
    _, links = _get_with_link_header(
        f"/repos/{username}/{repo_name}/commits?per_page=1"
    )
    if not links:
        # No Link header → either 0 or 1 commit; treat as non-zero but unknown
        return None

    last_url = links.get("last", "")
    if not last_url:
        return None

    # Extract page= value from the last URL
    for part in last_url.split("&"):
        if part.startswith("page=") or "page=" in part:
            try:
                page_str = part.split("page=")[-1].split("&")[0]
                return int(page_str)
            except ValueError:
                return None
    return None


# ---------------------------------------------------------------------------
# Main ingestor
# ---------------------------------------------------------------------------

def fetch_github_repos(
    username:      str,
    user_id:       str = "",
    include_forks: bool = False,
    max_repos:     int = MAX_REPOS,
) -> list[dict[str, Any]]:
    """
    Fetch public repositories for a GitHub user and return them as a list
    of raw_input dicts, each ready for normalize_to_evidence(raw, "GitHub").

    Parameters
    ----------
    username : str
        GitHub username to fetch repositories for.
    user_id : str, optional
        The ProofCV user ID to embed in each raw_input.
        Passed through to the normalizer so EvidenceItems are linked
        to the right user. Leave empty during standalone testing.
    include_forks : bool
        Whether to include forked repositories. Defaults to False —
        forks rarely represent the user's own work.
    max_repos : int
        Maximum number of repos to process. Defaults to 100.

    Returns
    -------
    list[dict]
        Each dict matches the raw_input contract for source_type="GitHub":
        {
            user_id:     str,
            name:        str,
            description: str | None,
            url:         str,
            language:    str | None,      # primary language
            languages:   list[str],       # all languages, ordered by usage
            topics:      list[str],
            created_at:  str,             # ISO 8601
            pushed_at:   str | None,      # ISO 8601, most recent push
            readme:      str | None,      # decoded README text
            commit_count: int | None,
            visibility:  str,             # "public" or "private"
        }

    Raises
    ------
    RuntimeError
        On rate limit, network error, or non-existent user.
    """
    if not username:
        raise ValueError("username must be a non-empty string")

    logger.info("Fetching repos for GitHub user: %s", username)

    # Fetch the repo list
    repos = _get(f"/users/{username}/repos?per_page={min(max_repos, 100)}&sort=updated")
    if repos is None:
        raise RuntimeError(f"GitHub user '{username}' not found.")
    if not isinstance(repos, list):
        raise RuntimeError(f"Unexpected response format from GitHub API.")

    raw_inputs: list[dict[str, Any]] = []

    for repo in repos[:max_repos]:
        # Skip forks unless requested
        if repo.get("fork") and not include_forks:
            logger.debug("Skipping fork: %s", repo.get("name"))
            continue

        # Skip archived repos (still useful to some users — kept as a future flag)
        repo_name = repo.get("name", "")
        if not repo_name:
            continue

        logger.info("Processing repo: %s", repo_name)

        # Per-repo detail requests with a small delay to be a polite API citizen
        time.sleep(REQUEST_DELAY_SECONDS)
        languages    = _fetch_languages(username, repo_name)
        readme       = _fetch_readme(username, repo_name)
        commit_count = _fetch_commit_count(username, repo_name)

        raw: dict[str, Any] = {
            # Identity
            "user_id":      user_id,
            "name":         repo_name,

            # Content
            "description":  repo.get("description") or None,
            "readme":       readme,

            # Source
            "url":          repo.get("html_url", ""),
            "visibility":   "private" if repo.get("private") else "public",

            # Languages
            # language  = primary language (GitHub's own field — quick signal for normalizer)
            # languages = full ordered list from the /languages endpoint
            "language":     repo.get("language") or (languages[0] if languages else None),
            "languages":    languages,

            # Topics (GitHub "tags" on repos)
            "topics":       repo.get("topics") or [],

            # Dates — ISO 8601 strings, never coerced
            "created_at":   repo.get("created_at") or None,
            "pushed_at":    repo.get("pushed_at")  or None,

            # Activity signal used by normalizer confidence scoring
            "commit_count": commit_count,
        }

        raw_inputs.append(raw)

    logger.info("Fetched %d repo(s) for %s", len(raw_inputs), username)
    return raw_inputs


# ---------------------------------------------------------------------------
# Demo / test runner
# ---------------------------------------------------------------------------

def _print_raw_input(raw: dict[str, Any], index: int) -> None:
    """Pretty-print a single raw_input dict for manual inspection."""
    print(f"\n{'─' * 60}")
    print(f"  Repo {index + 1}: {raw['name']}")
    print(f"{'─' * 60}")
    print(f"  url          : {raw['url']}")
    print(f"  description  : {raw['description']}")
    print(f"  language     : {raw['language']}")
    print(f"  languages    : {raw['languages']}")
    print(f"  topics       : {raw['topics']}")
    print(f"  created_at   : {raw['created_at']}")
    print(f"  pushed_at    : {raw['pushed_at']}")
    print(f"  commit_count : {raw['commit_count']}")
    print(f"  visibility   : {raw['visibility']}")
    readme_preview = (raw["readme"] or "")[:120].replace("\n", " ")
    print(f"  readme[:120] : {readme_preview or '(none)'}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    if len(sys.argv) < 2:
        print("Usage: python github_ingestor.py <github_username>")
        print("       GITHUB_TOKEN=ghp_xxx python github_ingestor.py <github_username>")
        sys.exit(1)

    target_username = sys.argv[1]

    token_status = "authenticated" if _TOKEN else "unauthenticated (60 req/hr limit)"
    print(f"\nProofCV GitHub Ingestor")
    print(f"User    : {target_username}")
    print(f"Token   : {token_status}")
    print(f"Forks   : excluded")

    try:
        results = fetch_github_repos(target_username)
    except RuntimeError as e:
        print(f"\nError: {e}")
        sys.exit(1)

    print(f"\nFetched {len(results)} repo(s)")

    for i, raw in enumerate(results):
        _print_raw_input(raw, i)

    print(f"\n{'═' * 60}")
    print(f"  Done. {len(results)} raw_input(s) ready for normalize_to_evidence().")
    print(f"{'═' * 60}\n")
