from database import db

CATEGORIES = ["Low", "Medium", "High", "Critical"]


def _count(sql, params=()):
    return db.query_one(sql, params)["n"]


def ppe_totals():
    return db.query_one("""
        SELECT COALESCE(SUM(helmet_ok), 0) AS helmet_ok,
               COALESCE(SUM(helmet_missing), 0) AS helmet_missing,
               COALESCE(SUM(vest_ok), 0) AS vest_ok,
               COALESCE(SUM(vest_missing), 0) AS vest_missing
        FROM workers""")


def percentage(good, bad):
    """None when there is nothing to judge, so we never show a made-up 100%."""
    total = good + bad
    return round(good * 100 / total, 1) if total else None


def summary():
    ppe = ppe_totals()
    by_type = {r["violation_type"]: r["n"] for r in db.query(
        "SELECT violation_type, COUNT(*) AS n FROM incidents GROUP BY violation_type")}
    incidents = sum(by_type.values())
    minutes = db.query_one("SELECT COALESCE(SUM(duration_seconds), 0) / 60.0 AS m "
                           "FROM videos WHERE media_type = 'video' AND status = 'completed'")["m"]
    video_incidents = _count("""SELECT COUNT(*) AS n FROM incidents i
        JOIN videos v ON v.id = i.video_id WHERE v.media_type = 'video'""")
    return {
        "workers": _count("SELECT COUNT(*) AS n FROM workers"),
        "incidents": incidents,
        "helmet_violations": by_type.get("no_helmet", 0),
        "vest_violations": by_type.get("no_vest", 0),
        "zone_violations": by_type.get("restricted_zone", 0),
        "proximity_violations": by_type.get("machinery_proximity", 0),
        "critical": _count("SELECT COUNT(*) AS n FROM risk_assessments WHERE category = 'Critical'"),
        "compliance": percentage(ppe["helmet_ok"] + ppe["vest_ok"],
                                 ppe["helmet_missing"] + ppe["vest_missing"]),
        "incidents_per_minute": round(video_incidents / minutes, 2) if minutes else None,
        "unread_notifications": _count(
            "SELECT COUNT(*) AS n FROM notifications WHERE is_read = 0"),
    }


def charts():
    risk = {r["category"]: r["n"] for r in db.query(
        "SELECT category, COUNT(*) AS n FROM risk_assessments GROUP BY category")}
    trend = db.query("""SELECT date(created_at) AS day, COUNT(*) AS n FROM incidents
                        GROUP BY day ORDER BY day DESC LIMIT 14""")[::-1]
    types = db.query("""SELECT violation_type AS name, COUNT(*) AS n FROM incidents
                        GROUP BY violation_type ORDER BY n DESC""")
    ppe = ppe_totals()
    return {
        "risk": {"labels": CATEGORIES, "values": [risk.get(c, 0) for c in CATEGORIES]},
        "trend": {"labels": [r["day"] for r in trend], "values": [r["n"] for r in trend]},
        "types": {"labels": [r["name"].replace("_", " ") for r in types],
                  "values": [r["n"] for r in types]},
        "compliance": {"labels": ["Helmet", "Safety vest"],
                       "values": [percentage(ppe["helmet_ok"], ppe["helmet_missing"]),
                                  percentage(ppe["vest_ok"], ppe["vest_missing"])]},
    }


def incident_list(filters=None, limit=500):
    filters = filters or {}
    sql = """SELECT i.*, v.original_name, v.media_type, r.score, r.category, r.method,
                    r.explanation, c.priority, c.summary, c.corrective_actions,
                    c.preventive_measures, c.source
             FROM incidents i
             JOIN videos v ON v.id = i.video_id
             LEFT JOIN risk_assessments r ON r.incident_id = i.id
             LEFT JOIN recommendations c ON c.incident_id = i.id
             WHERE 1 = 1"""
    params = []
    allowed = {"id": "i.id", "video_id": "i.video_id", "category": "r.category",
               "violation_type": "i.violation_type", "status": "i.status"}
    for key, column in allowed.items():
        if filters.get(key):
            sql += f" AND {column} = ?"
            params.append(filters[key])
    sql += " ORDER BY r.score DESC, i.id DESC LIMIT ?"
    return db.query(sql, [*params, limit])
