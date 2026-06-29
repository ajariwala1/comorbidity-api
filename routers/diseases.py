from fastapi import APIRouter, Depends, HTTPException, Query
from database.connection import get_connection
from database.diseases import (
    search_diseases,
    get_disease_by_icd,
    get_top_comorbidities,
    get_all_diseases,
)
from schemas.models import (
    DiseaseSearchResponse,
    DiseaseDetailResponse,
    ComorbidityResponse,
    DiseaseNode,
    ComorbidityEdge,
)

router = APIRouter(prefix="/diseases", tags=["Diseases"])


@router.get("/search", response_model=DiseaseSearchResponse)
async def search(
    q: str,
    gender: str = "male",
    limit: int = Query(default=10, le=50),
    conn=Depends(get_connection),
):
    results = await search_diseases(conn, q, gender, limit)
    return DiseaseSearchResponse(
        results=[DiseaseNode(**r) for r in results],
        count=len(results),
        gender=gender,
    )


@router.get("/{icd_code}", response_model=DiseaseDetailResponse)
async def get_disease(
    icd_code: str,
    gender: str = "male",
    conn=Depends(get_connection),
):
    disease = await get_disease_by_icd(conn, icd_code, gender)
    if not disease:
        raise HTTPException(status_code=404, detail="Disease not found")
    return DiseaseDetailResponse(disease=DiseaseNode(**disease), gender=gender)


@router.get("/{icd_code}/comorbidities", response_model=ComorbidityResponse)
async def get_comorbidities(
    icd_code: str,
    gender: str = "male",
    limit: int = Query(default=5, le=20),
    exclude_codes: str = Query(default="", description="Comma-separated ICD codes to exclude"),
    conn=Depends(get_connection),
):
    disease = await get_disease_by_icd(conn, icd_code, gender)
    if not disease:
        raise HTTPException(status_code=404, detail="Disease not found")

    excluded = {icd_code}
    if exclude_codes:
        for code in exclude_codes.split(","):
            code = code.strip()
            if code:
                excluded.add(code)

    results = await get_top_comorbidities(conn, icd_code, gender, limit, excluded)
    return ComorbidityResponse(
        disease_icd_code=disease["icd_code"],
        disease_long_title=disease["long_title"],
        disease_cnt_patients=disease["cnt_patients"],
        disease_mortality_rate=disease["mortality_rate"],
        gender=gender,
        comorbidities=[ComorbidityEdge(**r) for r in results],
        count=len(results),
    )