from aiomysql import Connection
from config import get_settings

settings = get_settings()


def get_nodes_table(gender: str) -> str:
    if gender.lower() == "female":
        return settings.TABLE_NODES_FEMALE
    return settings.TABLE_NODES_MALE


async def get_all_organs(conn: Connection) -> list:
    sql = f"""
        SELECT organ_id, organ_name
        FROM {settings.TABLE_ORGAN_SYSTEM}
        ORDER BY organ_id
    """
    async with conn.cursor() as cursor:
        await cursor.execute(sql)
        return await cursor.fetchall()


async def get_diseases_by_organ(conn: Connection, organ_id: int, gender: str = "male") -> list:
    table = get_nodes_table(gender)
    sql = f"""
        SELECT ID, Label, cnt_patients, Organ_System, num_patients, total_died, mean_died, organ_id
        FROM {table}
        WHERE organ_id = %s
        ORDER BY cnt_patients DESC
    """
    async with conn.cursor() as cursor:
        await cursor.execute(sql, (organ_id,))
        return await cursor.fetchall()


async def get_all_diseases_grouped_by_organ(conn: Connection, gender: str = "male") -> dict:
    table = get_nodes_table(gender)
    sql = f"""
        SELECT o.organ_id, o.organ_name, n.ID, n.Label, n.cnt_patients, 
               n.Organ_System, n.num_patients, n.total_died, n.mean_died
        FROM {settings.TABLE_ORGAN_SYSTEM} o
        LEFT JOIN {table} n ON o.organ_id = n.organ_id
        ORDER BY o.organ_id, n.cnt_patients DESC
    """
    async with conn.cursor() as cursor:
        await cursor.execute(sql)
        rows = await cursor.fetchall()

    # Group by organ
    grouped = {}
    for row in rows:
        oid = row["organ_id"]
        if oid not in grouped:
            grouped[oid] = {
                "organ_id": oid,
                "organ_name": row["organ_name"],
                "diseases": []
            }
        if row["ID"]:
            grouped[oid]["diseases"].append({
                "ID": row["ID"],
                "Label": row["Label"],
                "cnt_patients": row["cnt_patients"],
                "Organ_System": row["Organ_System"],
                "num_patients": row["num_patients"],
                "total_died": row["total_died"],
                "mean_died": row["mean_died"]
            })

    return list(grouped.values())