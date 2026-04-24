import dataclasses
import json
import sys
from datetime import date, datetime
from enum import Enum
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from ..auth import get_current_user
from ..config import settings
from ..db import get_evidence, list_evidence, save_evidence
from ..schemas import EvidenceOut, GitHubIngestRequest, ManualIngestRequest, UserOut

# Ensure domain modules (models, normalizer, github_ingestor) are importable
# when running via uvicorn from project root (pytest handles this via conftest.py)
_domain_path = str(Path(__file__).parent.parent.parent)
if _domain_path not in sys.path:
    sys.path.insert(0, _domain_path)

from github_ingestor import fetch_github_repos  # noqa: E402
from models import SourceType  # noqa: E402
from normalizer import IngestionError, normalize_to_evidence  # noqa: E402

router = APIRouter(prefix="/api/evidence", tags=["evidence"])


def _serialise(obj):
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    raise TypeError(f"Not serialisable: {type(obj)}")


def _item_to_out(item) -> EvidenceOut:
    d = dataclasses.asdict(item)
    return EvidenceOut(**json.loads(json.dumps(d, default=_serialise)))


CurrentUser = Annotated[UserOut, Depends(get_current_user)]


@router.post("/ingest/github", response_model=list[EvidenceOut])
async def ingest_github(body: GitHubIngestRequest, current_user: CurrentUser):
    try:
        raw_repos = fetch_github_repos(
            username=body.github_username,
            user_id=current_user.id,
            include_forks=body.include_forks,
            max_repos=body.max_repos,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    results = []
    for raw in raw_repos:
        try:
            item = normalize_to_evidence(raw, SourceType.GITHUB)
            item.user_id = current_user.id
            data_json = json.dumps(dataclasses.asdict(item), default=_serialise)
            save_evidence(current_user.id, item.id, data_json)
            results.append(_item_to_out(item))
        except IngestionError:
            continue

    return results


@router.post("/ingest/manual", response_model=EvidenceOut)
async def ingest_manual(body: ManualIngestRequest, current_user: CurrentUser):
    raw = {
        "user_id": current_user.id,
        "title": body.title,
        "description": body.description,
        "skills": body.skills,
        "tags": body.tags,
        "impact": body.impact,
        "date_start": body.date_start,
        "date_end": body.date_end,
        "proof_type": body.proof_type,
        "proof_notes": body.proof_notes,
        "source_url": body.source_url,
    }
    try:
        item = normalize_to_evidence(raw, SourceType.MANUAL)
    except IngestionError as exc:
        raise HTTPException(status_code=422, detail=exc.args)

    data_json = json.dumps(dataclasses.asdict(item), default=_serialise)
    save_evidence(current_user.id, item.id, data_json)
    return _item_to_out(item)


@router.get("", response_model=list[EvidenceOut])
async def list_my_evidence(current_user: CurrentUser):
    return [EvidenceOut(**item) for item in list_evidence(current_user.id)]


@router.get("/{evidence_id}", response_model=EvidenceOut)
async def get_my_evidence(evidence_id: str, current_user: CurrentUser):
    item = get_evidence(evidence_id, current_user.id)
    if not item:
        raise HTTPException(status_code=404, detail="Evidence item not found")
    return EvidenceOut(**item)
