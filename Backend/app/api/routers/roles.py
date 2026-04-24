import dataclasses
import json
import sys
import uuid
from datetime import date, datetime
from enum import Enum
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends

from ..auth import get_current_user
from ..db import list_roles, save_role
from ..schemas import RoleTargetCreate, RoleTargetOut, UserOut

_domain_path = str(Path(__file__).parent.parent.parent)
if _domain_path not in sys.path:
    sys.path.insert(0, _domain_path)

from models import RoleTarget  # noqa: E402

router = APIRouter(prefix="/api/roles", tags=["roles"])


def _serialise(obj):
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    raise TypeError(f"Not serialisable: {type(obj)}")


CurrentUser = Annotated[UserOut, Depends(get_current_user)]


@router.post("", response_model=RoleTargetOut, status_code=201)
async def create_role(body: RoleTargetCreate, current_user: CurrentUser):
    role = RoleTarget(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        title=body.title,
        organisation=body.organisation,
        jd_raw=body.jd_raw,
        priority_tags=body.priority_tags,
    )
    data_json = json.dumps(dataclasses.asdict(role), default=_serialise)
    save_role(current_user.id, role.id, data_json)
    return RoleTargetOut(
        id=role.id,
        user_id=role.user_id,
        title=role.title,
        organisation=role.organisation,
        jd_raw=role.jd_raw,
        required_skills=[],
        priority_tags=role.priority_tags,
        created_at=role.created_at.isoformat(),
    )


@router.get("", response_model=list[RoleTargetOut])
async def list_my_roles(current_user: CurrentUser):
    rows = list_roles(current_user.id)
    return [RoleTargetOut(**row) for row in rows]
