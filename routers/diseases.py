from collections import defaultdict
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
    DiseaseSearchGroup,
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
    raw = await search_diseases(conn, q, gender, limit)

    # Group by exact long_title match
    # Each group has one or two versions (ICD-9 and/or ICD-10)
    grouped: dict[str, list[DiseaseNode]] = defaultdict(list)
    for r in raw:
        node = DiseaseNode(**r)
        grouped[node.long_title].append(node)

    # Sort versions within each group: ICD-9 first, ICD-10 second
    results = []
    for long_title, versions in grouped.items():
        versions.sort(key=lambda n: n.icd_version)
        results.append(DiseaseSearchGroup(long_title=long_title, versions=versions))

    # Sort groups by highest cnt_patients across their versions
    results.sort(key=lambda g: max(v.cnt_patients for v in g.versions), reverse=True)

    return DiseaseSearchResponse(
        results=results,
        count=len(results),
        gender=gender,
    )


@router.get("/{icd_code}", response_model=DiseaseDetailResponse)
async def get_disease(
    icd_code: str,
    gender: str = "male",
    icd_version: int = 9,
    conn=Depends(get_connection),
):
    disease = await get_disease_by_icd(conn, icd_code, gender, icd_version)
    if not disease:
        raise HTTPException(status_code=404, detail="Disease not found")
    return DiseaseDetailResponse(disease=DiseaseNode(**disease), gender=gender)


@router.get("/{icd_code}/comorbidities", response_model=ComorbidityResponse)
async def get_comorbidities(
    icd_code: str,
    gender: str = "male",
    icd_version: int = 9,
    limit: int = Query(default=5, le=20),
    exclude_codes: str = Query(default="", description="Comma-separated ICD codes to exclude"),
    conn=Depends(get_connection),
):
    disease = await get_disease_by_icd(conn, icd_code, gender, icd_version)
    if not disease:
        raise HTTPException(status_code=404, detail="Disease not found")

    excluded = {icd_code}
    if exclude_codes:
        for code in exclude_codes.split(","):
            code = code.strip()
            if code:
                excluded.add(code)

    results = await get_top_comorbidities(conn, icd_code, gender, icd_version, limit, excluded)
    return ComorbidityResponse(
        disease_icd_code=disease["icd_code"],
        disease_long_title=disease["long_title"],
        disease_cnt_patients=disease["cnt_patients"],
        disease_mortality_rate=disease["mortality_rate"],
        gender=gender,
        icd_version=icd_version,
        comorbidities=[ComorbidityEdge(**r) for r in results],
        count=len(results),
    )