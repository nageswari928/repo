import os
import socket
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from azure_devops import fetch_repo
from config import get_ado_settings
from database import RepoDatabase
from repo_importer import analyze_repository, clone_repository

app = FastAPI(title="repo-analyzer")

cors_origins = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "*").split(",") if origin.strip()]
if not cors_origins or cors_origins == ["*"]:
    cors_origins = ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_available_port(preferred_port: int) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind(("127.0.0.1", preferred_port))
        except OSError:
            sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class ImportRepoRequest(BaseModel):
    repo_name: str
    organization: str | None = None
    project: str | None = None
    pat: str | None = None
    target_dir: str | None = None


@app.get("/")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/repos/{repo_name}")
def get_repo(repo_name: str, organization: str | None = None, project: str | None = None, pat: str | None = None) -> dict:
    settings = get_ado_settings()
    org = organization or settings["organization"]
    proj = project or settings["project"]
    token = pat or settings["pat"]

    if not org or not proj or not token:
        raise HTTPException(status_code=400, detail="Set ADO_ORGANIZATION, ADO_PROJECT, and ADO_PAT in the environment or pass them as query parameters.")

    try:
        repo = fetch_repo(org, proj, repo_name, token)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"organization": org, "project": proj, "repo": repo}


@app.post("/import-repo")
async def import_repo(
    payload: ImportRepoRequest | None = None,
    repo_name: str | None = None,
    organization: str | None = None,
    project: str | None = None,
    pat: str | None = None,
    target_dir: str | None = None,
) -> dict[str, Any]:
    body_data: dict[str, Any] = {}
    if payload is not None:
        body_data = payload.model_dump() if hasattr(payload, "model_dump") else payload.dict()

    settings = get_ado_settings()
    repo_to_import = repo_name or body_data.get("repo_name") or (payload.repo_name if payload is not None else None)
    requested_org = organization or body_data.get("organization") or (payload.organization if payload is not None else None)
    requested_project = project or body_data.get("project") or (payload.project if payload is not None else None)
    requested_pat = pat or body_data.get("pat") or (payload.pat if payload is not None else None)
    requested_target_dir = target_dir or body_data.get("target_dir") or (payload.target_dir if payload is not None else None)

    org = requested_org or settings["organization"]
    proj = requested_project or settings["project"]
    token = requested_pat or settings["pat"]

    if not repo_to_import:
        raise HTTPException(status_code=400, detail="repo_name is required.")
    if not org or not proj or not token:
        raise HTTPException(status_code=400, detail="Set ADO_ORGANIZATION, ADO_PROJECT, and ADO_PAT in the environment, request body, or query parameters.")

    try:
        repo = fetch_repo(org, proj, repo_to_import, token)
        print(f"Fetched repository: {repo}")
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    import_root = Path(requested_target_dir or Path(__file__).resolve().parent / "imported_repos")
    import_root.mkdir(parents=True, exist_ok=True)
    repo_path = import_root / repo_to_import

    try:
        cloned_path = clone_repository(repo["remoteUrl"], str(repo_path), branch=repo.get("defaultBranch", "").replace("refs/heads/", ""), pat=token)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    summary = analyze_repository(cloned_path)
    saved_payload = {
        "repo_name": repo_to_import,
        "organization": org,
        "project": proj,
        "remote_url": repo["remoteUrl"],
        "local_path": cloned_path,
        "analysis": summary,
        "folders": summary["folders"],
        "files": summary["files"],
        "classes": summary["classes"],
        "methods": summary["methods"],
        "file_details": summary["file_details"],
    }

    response_payload = {
        "message": "Repository imported and analyzed",
        "saved": saved_payload,
    }

    try:
        db = RepoDatabase()
        saved_response = db.save_summary(response_payload)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"MongoDB save failed: {exc}") from exc

    return saved_response


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "5000"))
    actual_port = get_available_port(port)
    print(f"Starting server on {host}:{actual_port}")
    uvicorn.run(app, host=host, port=actual_port)
