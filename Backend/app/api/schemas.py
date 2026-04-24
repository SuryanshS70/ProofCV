from typing import Optional
from pydantic import BaseModel


class UserCreate(BaseModel):
    name: str
    email: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    created_at: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class GitHubIngestRequest(BaseModel):
    github_username: str
    include_forks: bool = False
    max_repos: int = 100


class ManualIngestRequest(BaseModel):
    title: str
    description: str
    skills: list[str] = []
    tags: list[str] = []
    impact: Optional[str] = None
    date_start: Optional[str] = None
    date_end: Optional[str] = None
    proof_type: Optional[str] = None
    proof_notes: Optional[str] = None
    source_url: Optional[str] = None


class SkillOut(BaseModel):
    id: str
    name: str
    category: str
    aliases: list[str] = []


class EvidenceOut(BaseModel):
    id: str
    user_id: str
    title: str
    description: str
    source_type: str
    source_url: Optional[str] = None
    skills: list[SkillOut] = []
    tags: list[str] = []
    date_start: Optional[str] = None
    date_end: Optional[str] = None
    impact: Optional[str] = None
    confidence_score: float
    proof_type: Optional[str] = None
    proof_notes: Optional[str] = None
    ingestion_warnings: list[str] = []

    model_config = {"extra": "ignore"}


class RoleTargetCreate(BaseModel):
    title: str
    organisation: str
    jd_raw: str
    required_skills: list[str] = []
    priority_tags: list[str] = []


class RoleTargetOut(BaseModel):
    id: str
    user_id: str
    title: str
    organisation: str
    jd_raw: Optional[str] = None
    required_skills: list[str] = []
    priority_tags: list[str] = []
    created_at: str

    model_config = {"extra": "ignore"}
