from aiomysql import Connection
from config import get_settings

settings = get_settings()


def get_nodes_table(gender: str, icd_version: int = 9) -> str:
    if gender.lower() == "female":
        return f"nodes_female_icd{icd_version}"
    return f"nodes_male_icd{icd_version}"


def get_edges_table(gender: str, icd_version: int = 9) -> str:
    if gender.lower() == "female":
        return f"m_edges_female_icd{icd_version}"
    return f"m_edges_male_icd{icd_version}"


NODE_COLUMNS = """
    icd_code, long_title, gender, icd_version,
    cnt_patients, cnt_admissions,
    mortality_rate, readmission_rate_30d, avg_los_days,
    icu_admission_rate, avg_age, primary_dx_rate,
    snomed_concept_id, snomed_finding_site,
    uberon_id, matched_level, matched_name
"""


async def search_diseases(
    conn: Connection,
    query: str,
    gender: str = "male",
    limit: int = 10,
) -> list:
    """
    Search both ICD-9 and ICD-10 tables, return flat list tagged with icd_version.
    Results grouped by long_title on the router layer.
    """
    table9  = get_nodes_table(gender, 9)
    table10 = get_nodes_table(gender, 10)

    sql = f"""
        (
            SELECT {NODE_COLUMNS}
            FROM {table9}
            WHERE long_title LIKE %s
            ORDER BY cnt_patients DESC
            LIMIT %s
        )
        UNION ALL
        (
            SELECT {NODE_COLUMNS}
            FROM {table10}
            WHERE long_title LIKE %s
            ORDER BY cnt_patients DESC
            LIMIT %s
        )
    """
    async with conn.cursor() as cursor:
        await cursor.execute(sql, (f"%{query}%", limit, f"%{query}%", limit))
        return await cursor.fetchall()


async def get_disease_by_icd(
    conn: Connection,
    icd_code: str,
    gender: str = "male",
    icd_version: int = 9,
) -> dict | None:
    table = get_nodes_table(gender, icd_version)
    sql = f"""
        SELECT {NODE_COLUMNS}
        FROM {table}
        WHERE icd_code = %s
    """
    async with conn.cursor() as cursor:
        await cursor.execute(sql, (icd_code,))
        return await cursor.fetchone()


async def get_top_comorbidities(
    conn: Connection,
    icd_code: str,
    gender: str = "male",
    icd_version: int = 9,
    limit: int = 5,
    exclude_codes: set[str] = None,
) -> list:
    nodes_table = get_nodes_table(gender, icd_version)
    edges_table = get_edges_table(gender, icd_version)

    exclude_codes = exclude_codes or set()
    exclude_clause = ""
    exclude_params = []
    if exclude_codes:
        placeholders = ", ".join(["%s"] * len(exclude_codes))
        exclude_clause = f"AND n.icd_code NOT IN ({placeholders})"
        exclude_params = list(exclude_codes)

    sql = f"""
        SELECT
            n.icd_code                  AS connected_icd_code,
            n.long_title                AS connected_long_title,
            n.snomed_finding_site       AS connected_snomed_finding_site,
            n.uberon_id                 AS connected_uberon_id,
            n.cnt_patients              AS connected_cnt_patients,
            n.mortality_rate            AS connected_mortality_rate,
            e.count_patients            AS pair_count_patients,
            e.jaccard                   AS pair_jaccard,
            e.sci                       AS pair_sci,
            e.shared_mortality_rate     AS pair_shared_mortality_rate,
            e.shared_icu_rate           AS pair_shared_icu_rate,
            e.avg_days_between          AS pair_avg_days_between,
            e.peak_age_group            AS pair_peak_age_group,
            root.cnt_patients           AS disease_cnt_patients,
            root.mortality_rate         AS disease_mortality_rate,
            root.long_title             AS disease_long_title
        FROM {edges_table} e
        JOIN {nodes_table} n ON (
            CASE WHEN e.source = %s THEN e.target ELSE e.source END = n.icd_code
        )
        JOIN {nodes_table} root ON root.icd_code = %s
        WHERE (e.source = %s OR e.target = %s)
        AND n.icd_code != %s
        {exclude_clause}
        ORDER BY e.jaccard DESC
        LIMIT %s
    """

    params = [icd_code, icd_code, icd_code, icd_code, icd_code] + exclude_params + [limit]

    async with conn.cursor() as cursor:
        await cursor.execute(sql, params)
        return await cursor.fetchall()


async def get_all_diseases(
    conn: Connection,
    gender: str = "male",
    icd_version: int = 9,
) -> list:
    table = get_nodes_table(gender, icd_version)
    sql = f"""
        SELECT {NODE_COLUMNS}
        FROM {table}
        ORDER BY cnt_patients DESC
    """
    async with conn.cursor() as cursor:
        await cursor.execute(sql)
        return await cursor.fetchall()