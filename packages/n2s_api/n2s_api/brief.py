"""DTOs for personalized brief builder worker ↔ web internal API."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import BaseModel, Field, field_validator, model_validator

BriefStatus = Literal["pending", "ready", "failed"]
BriefCandidateKind = Literal["article", "thread"]
BriefWorkerAction = Literal[
    "build",
    "record_preference",
    "erase_preferences",
    "list_preferences",
    "delete_preference",
]


class BriefBuilderRequest(BaseModel):
    """Lambda payload from Django (Event or RequestResponse)."""

    action: BriefWorkerAction = "build"
    user_id: int
    brief_id: int | None = None
    """Required when action=build."""
    preference_text: str = ""
    """Required when action=record_preference — free-text signal for AgentCore."""
    memory_record_id: str = ""
    """Required when action=delete_preference."""

    @field_validator("user_id")
    @classmethod
    def _positive_user(cls, value: int) -> int:
        if value < 1:
            raise ValueError("user_id must be positive")
        return value


class BriefCandidateDTO(BaseModel):
    kind: BriefCandidateKind = "article"
    article_id: int
    """Article id, or lead article id when kind=thread."""
    story_thread_id: int | None = None
    title: str
    url: str = ""
    summary: str = ""
    source: str = ""
    published_at: str = ""
    impact_tier: str = ""
    story_label: str = ""
    place_label: str = ""
    country_code: str = ""
    geo_level: str = ""
    admin1: str = ""
    locality: str = ""
    latitude: float | None = None
    longitude: float | None = None
    themes: list[str] = Field(default_factory=list)
    score: float = 0.0
    article_count: int = 1

    @property
    def candidate_id(self) -> str:
        if self.kind == "thread" and self.story_thread_id is not None:
            return f"thread:{self.story_thread_id}"
        return f"article:{self.article_id}"


class BriefLocationDTO(BaseModel):
    label: str
    country_code: str = ""
    admin1: str = ""
    locality: str = ""
    geo_level: str = ""
    latitude: float | None = None
    longitude: float | None = None


class BriefThemeAffinityDTO(BaseModel):
    slug: str
    label: str
    more_count: int = 0
    less_count: int = 0
    weight: float = 0.0


class BriefUserContextResponse(BaseModel):
    user_id: int
    languages: list[str] = Field(default_factory=list)
    locations: list[BriefLocationDTO] = Field(default_factory=list)
    theme_affinities: list[BriefThemeAffinityDTO] = Field(default_factory=list)
    candidates: list[BriefCandidateDTO] = Field(default_factory=list)


class PreferenceMemoryDTO(BaseModel):
    id: str
    text: str


class BriefItemUpsert(BaseModel):
    kind: BriefCandidateKind = "article"
    article_id: int | None = None
    story_thread_id: int | None = None
    rank: int
    score: float = 0.0
    reason: str = ""

    @field_validator("rank")
    @classmethod
    def _rank_positive(cls, value: int) -> int:
        if value < 1:
            raise ValueError("rank must be >= 1")
        return value

    @model_validator(mode="after")
    def _xor_target(self) -> Self:
        has_article = self.article_id is not None
        has_thread = self.story_thread_id is not None
        if self.kind == "article":
            if not has_article or has_thread:
                raise ValueError("kind=article requires article_id and no story_thread_id")
        elif self.kind == "thread":
            if not has_thread:
                raise ValueError("kind=thread requires story_thread_id")
        else:
            raise ValueError(f"unknown kind: {self.kind}")
        return self


class BriefCompleteRequest(BaseModel):
    brief_id: int
    user_id: int
    status: Literal["ready", "failed"]
    error: str = ""
    items: list[BriefItemUpsert] = Field(default_factory=list)

    @field_validator("items")
    @classmethod
    def _ready_needs_items(
        cls, value: list[BriefItemUpsert], info: object
    ) -> list[BriefItemUpsert]:
        return value


class BriefCompleteResponse(BaseModel):
    brief_id: int
    status: BriefStatus
    item_count: int = 0


class StorySummarizerRequest(BaseModel):
    """Lambda payload to (re)generate a non-personal story-thread summary."""

    story_thread_id: int

    @field_validator("story_thread_id")
    @classmethod
    def _positive_thread(cls, value: int) -> int:
        if value < 1:
            raise ValueError("story_thread_id must be positive")
        return value


ThreadLocalizationLanguage = Literal["en", "fr", "de"]
PRODUCT_THREAD_LANGUAGES: tuple[ThreadLocalizationLanguage, ...] = ("en", "fr", "de")


class StoryThreadMemberDTO(BaseModel):
    title: str
    summary: str = ""
    source: str = ""
    published_at: str = ""
    language: str = ""


class StoryThreadSummaryContextResponse(BaseModel):
    story_thread_id: int
    label: str = ""
    articles: list[StoryThreadMemberDTO] = Field(default_factory=list)


class StoryThreadLocalizationDTO(BaseModel):
    language: ThreadLocalizationLanguage
    label: str = Field(
        default="",
        description="Short thread title in this language (about 3–6 words); never empty.",
    )
    summary: str = Field(
        default="",
        description="2–4 sentence neutral digest in this language.",
    )

    @field_validator("label")
    @classmethod
    def _trim_label(cls, value: str) -> str:
        return (value or "").strip()[:300]

    @field_validator("summary")
    @classmethod
    def _trim_summary(cls, value: str) -> str:
        return (value or "").strip()[:8000]


class StoryThreadLocalizationCopy(BaseModel):
    """Label + summary for one product language (LLM structured-output block)."""

    label: str = Field(
        description="Short thread title in this language (about 3–6 words); never empty.",
    )
    summary: str = Field(
        description="2–4 sentence neutral digest in this language.",
    )

    @field_validator("label")
    @classmethod
    def _trim_label(cls, value: str) -> str:
        return (value or "").strip()[:300]

    @field_validator("summary")
    @classmethod
    def _trim_summary(cls, value: str) -> str:
        return (value or "").strip()[:8000]


class StoryThreadMultilangDigest(BaseModel):
    """Structured LLM output with required en/fr/de blocks (not a variable list).

    Fixed fields keep Bedrock tool/JSON schema from omitting a product language.
    """

    en: StoryThreadLocalizationCopy
    fr: StoryThreadLocalizationCopy
    de: StoryThreadLocalizationCopy

    def _by_language(self) -> dict[ThreadLocalizationLanguage, StoryThreadLocalizationCopy]:
        return {"en": self.en, "fr": self.fr, "de": self.de}

    @model_validator(mode="after")
    def _require_nonempty_labels(self) -> Self:
        empty_labels = [
            code for code, block in self._by_language().items() if not (block.label or "").strip()
        ]
        if empty_labels:
            raise ValueError(f"empty label for: {', '.join(empty_labels)}")
        return self

    def to_localizations(self) -> list[StoryThreadLocalizationDTO]:
        """Stable product-language order for the web update API."""
        by_lang = self._by_language()
        return [
            StoryThreadLocalizationDTO(
                language=code,
                label=by_lang[code].label,
                summary=by_lang[code].summary,
            )
            for code in PRODUCT_THREAD_LANGUAGES
        ]

    @property
    def localizations(self) -> list[StoryThreadLocalizationDTO]:
        return self.to_localizations()


class StoryThreadSummaryUpdateRequest(BaseModel):
    story_thread_id: int
    localizations: list[StoryThreadLocalizationDTO] = Field(default_factory=list)
    """Preferred: per-language label+summary rows (en/fr/de)."""
    summary: str = ""
    """Deprecated single English summary; used only when localizations is empty."""

    @field_validator("story_thread_id")
    @classmethod
    def _positive_thread(cls, value: int) -> int:
        if value < 1:
            raise ValueError("story_thread_id must be positive")
        return value

    @model_validator(mode="after")
    def _require_copy(self) -> Self:
        if self.localizations:
            by_lang = {row.language: row for row in self.localizations}
            if "en" not in by_lang and not (self.summary or "").strip():
                raise ValueError("en localization or summary is required")
            return self
        if not (self.summary or "").strip():
            raise ValueError("localizations or summary is required")
        return self


class StoryThreadSummaryUpdateResponse(BaseModel):
    story_thread_id: int
    summarized_at: str
    summary_chars: int = 0
    localization_count: int = 0
