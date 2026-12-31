
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
)


# Reusable validated string types
FullName = Annotated[
    str,
    StringConstraints(
        min_length=2,
        max_length=100,
        strip_whitespace=True,
    ),
]

RepositoryName = Annotated[
    str,
    StringConstraints(
        min_length=1,
        max_length=150,
        strip_whitespace=True,
    ),
]

BranchName = Annotated[
    str,
    StringConstraints(
        min_length=1,
        max_length=150,
        strip_whitespace=True,
    ),
]


# ---------------- Authentication ----------------

class UserRegister(BaseModel):
    full_name: FullName
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    role: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---------------- Repository management ----------------

class RepositoryCreate(BaseModel):
    name: RepositoryName
    provider: Literal["github", "gitlab", "local"] = "github"
    remote_url: str | None = Field(default=None, max_length=500)
    default_branch: BranchName = "main"
    description: str = Field(default="", max_length=5000)


class RepositoryResponse(BaseModel):
    id: int
    name: str
    provider: str
    remote_url: str | None
    default_branch: str
    description: str
    status: str
    owner_id: int

    model_config = ConfigDict(from_attributes=True)
