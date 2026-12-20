"""Private offline analysis. No external calls, publication, storage or auto-promotion."""
from collections import defaultdict
import math
from statistics import median

from .technical_evidence import ACCOUNT, timestamp


def _number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def _median(rows, field):
    values = [row[field] for row in rows if _number(row.get(field))]
    return median(values) if values else None


def _total(rows, field):
    values = [row.get(field) for row in rows]
    return sum(values) if values and all(map(_number, values)) else None


def summarize(receipts, snapshots, *, hours=24):
    """Use one observation per confirmed ID closest to the target retrieval age.

    Provider refresh time is not inferred. Distinct slots, durations, mixes,
    series, render formats and openings are always reported separately.
    """
    if hours not in (24, 72, 168):
        raise ValueError("Unsupported horizon")
    tolerance = 2 if hours == 168 else 3
    by_id, duplicates = {}, set()
    for rec in receipts:
        key = rec.get("instagram_media_id")
        if not isinstance(key, str) or not key.isascii() or not key.isdecimal():
            continue
        if key in by_id:
            duplicates.add(key)
        by_id[key] = rec
    selected, followers = {}, {}
    for snap in snapshots:
        if snap.get("account") != ACCOUNT or snap.get("source") != "Windsor.ai Instagram":
            continue
        try:
            now = timestamp(snap.get("retrieved_at"))
        except ValueError:
            continue
        profile = snap.get("profile") or {}
        count = profile.get("followers_count")
        if profile.get("username") == "umbral.terror" and type(count) is int and count >= 0:
            followers[now] = count
        for row in snap.get("rows", []):
            key = row.get("media_id")
            rec = by_id.get(key)
            if (not rec or key in duplicates or rec.get("verification") != "published_media_read_back"
                    or not rec.get("permalink") or row.get("media_permalink") != rec["permalink"]
                    or rec.get("slot") not in ("09", "21")):
                continue
            try:
                age = (now - timestamp(rec.get("published_at"))).total_seconds() / 3600
            except ValueError:
                continue
            dist = abs(hours - age)
            if dist > tolerance or (key in selected and dist >= selected[key][0]):
                continue
            skip, watch, reach = (row.get(k) for k in ("media_reel_skip_rate",
                                                    "media_reel_avg_watch_time", "media_reach"))
            duration = rec.get("duration_seconds")
            if (not all(map(_number, [skip, watch, reach, duration]))
                    or skip > 1 or not reach or not duration):
                continue
            mix = rec.get("technical_profile") or {}
            group = (rec.get("series", "history"), rec["slot"], rec.get("render_format") or "standard",
                     rec.get("opening_hook_version") or rec.get("editorial_protocol") or "unknown",
                     mix.get("experiment"), mix.get("arm"), int(duration // 10) * 10)
            selected[key] = (dist, group, {**row, "age": age, "seconds": watch/1000,
                                          "ratio": watch/1000/duration})
    groups = defaultdict(list)
    for _, group, row in selected.values():
        groups[group].append(row)
    result = []
    for group, rows in groups.items():
        result.append(dict(zip(("series", "slot", "format", "opening", "experiment", "arm",
                                "duration_band_start"), group),
                           posts=len(rows), median_retrieval_hours=_median(rows, "age"),
                           median_skip=_median(rows, "media_reel_skip_rate"),
                           median_watch_seconds=_median(rows, "seconds"),
                           median_watch_fraction=_median(rows, "ratio"),
                           median_reach=_median(rows, "media_reach"),
                           shares=_total(rows, "media_shares"), saves=_total(rows, "media_saved"),
                           comments=_total(rows, "media_comments_count")))
    dates = sorted(followers)
    return {"retrieval_horizon_hours": hours, "matched_posts": len(selected), "groups": result,
            "account_followers": {d.isoformat(): followers[d] for d in dates},
            "net_followers": followers[dates[-1]] - followers[dates[0]] if len(dates) > 1 else None,
            "followers_attributed_to_reels": None, "automatic_changes": False}
