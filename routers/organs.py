from fastapi import APIRouter, Depends, Query
from database.connection import get_connection
from database.organs import get_all_organs, get_diseases_by_organ, get_all_diseases_grouped_by_organ
from schemas.models import OrganListResponse, OrganSystem

router = APIRouter(prefix="/organs", tags=["Organs"])


@router.get("", response_model=OrganListResponse)
async def list_organs(conn=Depends(get_connection)):
    results = await get_all_organs(conn)
    return OrganListResponse(
        organs=[OrganSystem(**r) for r in results],
        count=len(results)
    )


@router.get("/clustered")
async def get_clustered(
    gender: str = "male",
    top_n: int = Query(default=15, le=50),
    jaccard_min: float = Query(default=0.05),
    conn=Depends(get_connection),
):
    from config import get_settings
    settings = get_settings()

    nodes_table = settings.TABLE_NODES_FEMALE if gender == "female" else settings.TABLE_NODES_MALE
    edges_table = settings.TABLE_EDGES_FEMALE if gender == "female" else settings.TABLE_EDGES_MALE

    # ── 1. Get all organs ──────────────────────────────────────────
    async with conn.cursor() as cursor:
        await cursor.execute("SELECT organ_id, organ_name FROM organ_system ORDER BY organ_id")
        organs_raw = await cursor.fetchall()

    # ── 2. Get top N diseases per organ by cnt_patients ────────────
    organs = []
    all_disease_ids = set()

    for organ in organs_raw:
        async with conn.cursor() as cursor:
            await cursor.execute(f"""
                SELECT ID, Label, cnt_patients, Organ_System, num_patients, total_died, mean_died, organ_id
                FROM {nodes_table}
                WHERE organ_id = %s
                ORDER BY cnt_patients DESC
                LIMIT %s
            """, (organ["organ_id"], top_n))
            diseases = await cursor.fetchall()

        for d in diseases:
            all_disease_ids.add(d["ID"])

        organs.append({
            "organ_id": organ["organ_id"],
            "organ_name": organ["organ_name"],
            "diseases": list(diseases)
        })

    # ── 3. Get edges between all those disease nodes ───────────────
    if not all_disease_ids:
        return {"gender": gender, "organs": organs, "edges": []}

    ids_tuple = tuple(all_disease_ids)
    placeholders = ",".join(["%s"] * len(ids_tuple))

    async with conn.cursor() as cursor:
        await cursor.execute(f"""
            SELECT
                LEAST(e.source, e.target) as source,
                GREATEST(e.source, e.target) as target,
                MAX(e.count_patients) as count_patients,
                MAX(e.jaccard) as jaccard,
                MAX(e.mean_died) as mean_died,
                MAX(e.sci) as sci,
                MAX(e.cnt_pair1) as cnt_pair1,
                MAX(e.cnt_pair2) as cnt_pair2,
                src.organ_id as source_organ,
                tgt.organ_id as target_organ
            FROM {edges_table} e
            JOIN {nodes_table} src ON LEAST(e.source, e.target) = src.ID
            JOIN {nodes_table} tgt ON GREATEST(e.source, e.target) = tgt.ID
            WHERE e.source IN ({placeholders})
            AND e.target IN ({placeholders})
            AND e.jaccard >= %s
            GROUP BY 
                LEAST(e.source, e.target), 
                GREATEST(e.source, e.target),
                src.organ_id,
                tgt.organ_id
            ORDER BY jaccard DESC
        """, (*ids_tuple, *ids_tuple, jaccard_min))
        edges_raw = await cursor.fetchall()

    edges = [
        {
            "source_id": e["source"],
            "target_id": e["target"],
            "source_organ": e["source_organ"],
            "target_organ": e["target_organ"],
            "jaccard": e["jaccard"],
            "count_patients": e["count_patients"],
            "mean_died": e["mean_died"],
            "sci": e["sci"],
            "cnt_pair1": e["cnt_pair1"],
            "cnt_pair2": e["cnt_pair2"],
        }
        for e in edges_raw
    ]

    # ── 4. Compute top 7 cross-organ connections per organ ─────────
    from collections import defaultdict

    # Build organ name lookup
    organ_name_map = {o["organ_id"]: o["organ_name"] for o in organs}

    # Group cross-organ edges by source_organ
    organ_edge_map = defaultdict(list)
    for e in edges:
        if e["source_organ"] != e["target_organ"]:
            organ_edge_map[e["source_organ"]].append(e)
            organ_edge_map[e["target_organ"]].append(e)

    # For each organ pick top 7 per target organ
    organ_connects_to = {}
    for organ_id, organ_edges in organ_edge_map.items():
        # Group edges by the other organ
        by_target = defaultdict(list)
        for e in organ_edges:
            other_organ = e["target_organ"] if e["source_organ"] == organ_id else e["source_organ"]
            by_target[other_organ].append(e)

        # Take top 7 per target organ, sorted by jaccard
        top_edges = []
        for target_edges in by_target.values():
            top_edges.extend(sorted(target_edges, key=lambda x: x["jaccard"], reverse=True)[:7])

        organ_connects_to[organ_id] = [
            {
                "source_id": e["source_id"],
                "target_id": e["target_id"],
                "source_organ": e["source_organ"],
                "source_organ_name": organ_name_map.get(
                    e["source_organ"] if e["source_organ"] == organ_id else e["target_organ"], ""
                ),
                "target_organ": e["target_organ"],
                "target_organ_name": organ_name_map.get(
                    e["target_organ"] if e["source_organ"] == organ_id else e["source_organ"], ""
                ),
                "mean_died": e["mean_died"],
                "jaccard": e["jaccard"],
                "count_patients": e["count_patients"],
            }
            for e in top_edges
        ]

    # Attach to organs
    for organ in organs:
        organ["connects_to"] = organ_connects_to.get(organ["organ_id"], [])

    return {"gender": gender, "organs": organs, "edges": edges}