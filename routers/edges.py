from fastapi import APIRouter, Depends, HTTPException, Query
from database.connection import get_connection
from database.diseases import get_disease_by_icd, get_top_comorbidities

router = APIRouter(prefix="/edges", tags=["Edges"])


@router.get("/{icd_code}")
async def get_disease_edges(
    icd_code: str,
    gender: str = "male",
    limit: int = Query(default=10, le=50),
    conn=Depends(get_connection),
):
    """All edges from a disease node — used for highlighting on click in Mode 2."""
    disease = await get_disease_by_icd(conn, icd_code, gender)
    if not disease:
        raise HTTPException(status_code=404, detail="Disease not found")

    comorbidities = await get_top_comorbidities(conn, icd_code, gender, limit)

    edges = [
        {
            "source_icd_code":          icd_code,
            "source_label":             disease["long_title"],
            "source_snomed_finding_site": disease["snomed_finding_site"],
            "target_icd_code":          c["connected_icd_code"],
            "target_label":             c["connected_long_title"],
            "target_snomed_finding_site": c["connected_snomed_finding_site"],
            "jaccard":                  c["pair_jaccard"],
            "count_patients":           c["pair_count_patients"],
            "shared_mortality_rate":    c["pair_shared_mortality_rate"],
            "sci":                      c["pair_sci"],
            "avg_days_between":         c["pair_avg_days_between"],
            "peak_age_group":           c["pair_peak_age_group"],
        }
        for c in comorbidities
    ]

    return {
        "icd_code":    icd_code,
        "disease_long_title": disease["long_title"],
        "gender":      gender,
        "edges":       edges,
        "count":       len(edges)
    }


@router.get("/detail/between")
async def get_edge_between(
    source_icd: str,
    target_icd: str,
    gender: str = "male",
    conn=Depends(get_connection),
):
    """Single edge detail — used for the info panel when clicking a line in Mode 2."""
    source = await get_disease_by_icd(conn, source_icd, gender)
    target = await get_disease_by_icd(conn, target_icd, gender)

    if not source or not target:
        raise HTTPException(status_code=404, detail="One or both diseases not found")

    comorbidities = await get_top_comorbidities(conn, source_icd, gender, limit=200)
    edge = next((c for c in comorbidities if c["connected_icd_code"] == target_icd), None)

    if not edge:
        raise HTTPException(status_code=404, detail="No edge found between these two diseases")

    return {
        "source": {
            "icd_code":           source_icd,
            "label":              source["long_title"],
            "snomed_finding_site": source["snomed_finding_site"],
            "cnt_patients":       source["cnt_patients"],
            "mortality_rate":     source["mortality_rate"],
        },
        "target": {
            "icd_code":           target_icd,
            "label":              target["long_title"],
            "snomed_finding_site": target["snomed_finding_site"],
            "cnt_patients":       target["cnt_patients"],
            "mortality_rate":     target["mortality_rate"],
        },
        "edge": {
            "jaccard":               edge["pair_jaccard"],
            "count_patients":        edge["pair_count_patients"],
            "sci":                   edge["pair_sci"],
            "shared_mortality_rate": edge["pair_shared_mortality_rate"],
            "shared_icu_rate":       edge["pair_shared_icu_rate"],
            "avg_days_between":      edge["pair_avg_days_between"],
            "peak_age_group":        edge["pair_peak_age_group"],
        }
    }