from pydantic import BaseModel, Field
from typing import Optional


# ──────────────────────────────────────────────
# Disease Models
# ──────────────────────────────────────────────

class DiseaseNode(BaseModel):
    icd_code: str
    icd_version: int                          # 9 or 10 — critical for routing
    long_title: str
    gender: str
    cnt_patients: int
    cnt_admissions: int
    mortality_rate: float | None = None
    readmission_rate_30d: float | None = None
    avg_los_days: float | None = None
    icu_admission_rate: float | None = None
    avg_age: float | None = None
    primary_dx_rate: float | None = None
    snomed_concept_id: str | None = None
    snomed_finding_site: str | None = None
    uberon_id: str | None = None
    matched_level: str | None = None
    matched_name: str | None = None


# ──────────────────────────────────────────────
# Search Response Models — grouped by long_title
# ──────────────────────────────────────────────

class DiseaseSearchGroup(BaseModel):
    """
    One group in the search dropdown.
    If versions has 1 entry  → single row, no submenu.
    If versions has 2 entries → show submenu with ICD-9 / ICD-10 options.
    """
    long_title: str
    versions: list[DiseaseNode]


class DiseaseSearchResponse(BaseModel):
    results: list[DiseaseSearchGroup]
    count: int          # number of groups
    gender: str


class DiseaseDetailResponse(BaseModel):
    disease: DiseaseNode
    gender: str


# ──────────────────────────────────────────────
# Comorbidity / Edge Models
# ──────────────────────────────────────────────

class ComorbidityEdge(BaseModel):
    connected_icd_code: str
    connected_long_title: str
    connected_snomed_finding_site: str | None = None
    connected_uberon_id: str | None = None
    connected_cnt_patients: int
    connected_mortality_rate: float | None = None
    # Pair/joint stats
    pair_count_patients: int | None = None
    pair_jaccard: float | None = None
    pair_sci: float | None = None
    pair_shared_mortality_rate: float | None = None
    pair_shared_icu_rate: float | None = None
    pair_avg_days_between: float | None = None
    pair_peak_age_group: str | None = None


class ComorbidityResponse(BaseModel):
    disease_icd_code: str
    disease_long_title: str
    disease_cnt_patients: int
    disease_mortality_rate: float | None = None
    gender: str
    icd_version: int
    comorbidities: list[ComorbidityEdge]
    count: int


# ──────────────────────────────────────────────
# Organ Models
# ──────────────────────────────────────────────

class OrganSystem(BaseModel):
    organ_id: int
    organ_name: str


class OrganWithDiseases(BaseModel):
    organ_id: int
    organ_name: str
    diseases: list[DiseaseNode]


class OrganListResponse(BaseModel):
    organs: list[OrganSystem]
    count: int


class OrganDiseasesResponse(BaseModel):
    organ_id: int
    gender: str
    diseases: list[DiseaseNode]
    count: int


class OrganGroupedResponse(BaseModel):
    gender: str
    organs: list[OrganWithDiseases]


# ──────────────────────────────────────────────
# AI Request Models
# ──────────────────────────────────────────────

class DiseaseSectionRequest(BaseModel):
    icd_code: str
    icd_version: int = 9
    section: str
    gender: str = "male"


class ChainRequest(BaseModel):
    icd_codes: list[str] = Field(..., min_length=2)
    icd_version: int = 9
    gender: str = "male"


class ChatRequest(BaseModel):
    question: str
    icd_codes: list[str]
    icd_version: int = 9
    gender: str = "male"


# ──────────────────────────────────────────────
# AI Response Models
# ──────────────────────────────────────────────

class AIContentResponse(BaseModel):
    content: str
    cached: bool


class AIQuestionsResponse(BaseModel):
    questions: list[str]
    cached: bool