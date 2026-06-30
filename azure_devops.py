import base64
import os
from typing import Any, Dict
from urllib.parse import quote

import requests


def _build_headers(pat: str) -> Dict[str, str]:
    token = base64.b64encode(f":{pat}".encode("utf-8")).decode("utf-8")
    return {
        "Authorization": f"Basic {token}",
        "Content-Type": "application/json",
    }


def _verify_ssl() -> bool:
    return os.getenv("ADO_VERIFY_SSL", "true").lower() not in {"0", "false", "no"}


def fetch_repo(organization: str, project: str, repo_name: str, pat: str) -> Dict[str, Any]:
    if not repo_name:
        raise ValueError("repo_name is required")
    if not organization or not project or not pat:
        raise ValueError("organization, project, and pat are required")

    encoded_org = quote(organization, safe="")
    encoded_project = quote(project, safe="")
    url = f"https://dev.azure.com/{encoded_org}/{encoded_project}/_apis/git/repositories?api-version=7.1"

    try:
        response = requests.get(url, headers=_build_headers(pat), timeout=10, verify=_verify_ssl())
        response.raise_for_status()
    except requests.RequestException as exc:
        raise RuntimeError(f"Azure DevOps request failed: {exc}") from exc

    payload = response.json()
    repositories = payload.get("value", [])

    for repo in repositories:
        if repo.get("name", "").lower() == repo_name.lower():
            return {
                "name": repo.get("name"),
                "id": repo.get("id"),
                "webUrl": repo.get("webUrl"),
                "remoteUrl": repo.get("remoteUrl"),
                "defaultBranch": repo.get("defaultBranch"),
            }

    raise LookupError(f"Repository '{repo_name}' was not found in project '{project}'.")