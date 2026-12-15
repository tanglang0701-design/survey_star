from pydantic import BaseModel, Field


class RegisterIn(BaseModel):
    username: str
    password: str
    nickname: str | None = None


class LoginIn(BaseModel):
    username: str
    password: str


class PasswordIn(BaseModel):
    old_password: str
    new_password: str


class TokenCreateIn(BaseModel):
    name: str
    expires_in_days: int | None = 90


class ExportLinkIn(BaseModel):
    format: str = "xlsx"


class SurveyCreateIn(BaseModel):
    type: str
    title: str | None = None


class SurveyUpdateIn(BaseModel):
    title: str | None = None
    description: str | None = None
    settings: dict | None = None


class PageIn(BaseModel):
    html: str = ""


class QuestionIn(BaseModel):
    id: int | None = None
    type: str
    title: str = ""
    description: str = ""
    required: bool = False
    is_hidden: bool = False
    config: dict = Field(default_factory=dict)
    score: float = 0
    correct_answer: dict | None = None
    analysis: str = ""


class DesignSaveIn(BaseModel):
    questions: list[QuestionIn] = Field(default_factory=list)


class SubmitIn(BaseModel):
    token: str | None = None
    answers: dict[str, object] = Field(default_factory=dict)
    auto_submit: bool = False


class GradeItemIn(BaseModel):
    question_id: int
    score: float
    comment: str | None = None


class GradeIn(BaseModel):
    grades: list[GradeItemIn] = Field(default_factory=list)


class ConsumePointsIn(BaseModel):
    amount: int = Field(gt=0, le=100000)
    remark: str = Field(default="", max_length=255)
    ref_type: str | None = Field(default=None, max_length=50)
    ref_id: str | None = Field(default=None, max_length=64)
