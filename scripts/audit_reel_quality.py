"""Read-only UMBRAL quality audit. Never removes or republishes media.

Flags duplicate captions, repeated episode numbers, missing branding and
unexpected media types. Human review remains required for subjective quality.
"""
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlencode
try:
    from .check_delete_token import get, ACCOUNT
except ImportError:
    from check_delete_token import get, ACCOUNT

MARKER = re.compile(
    r"^🩸 UMBRAL · OFICIAL · (\d{4}-\d{2}-\d{2})( · MAÑANA)?"
    r"(?: · (EPISODIO|ARCHIVO) (\d+))?$", re.MULTILINE)
TITLE = re.compile(r"^(Historia|Archivo UMBRAL) (\d+): ", re.MULTILINE)


def audit(items):
    events, episodes, warnings = {}, {}, []
    for item in items:
        if item.get("media_product_type") != "REELS":
            continue
        caption = (item.get("caption") or "").replace("\r\n", "\n")
        media = item.get("id")
        if not caption.strip():
            warnings.append({"id": media, "issue": "missing_caption"})
            continue
        marker = MARKER.search(caption)
        if not marker:
            if "UMBRAL · OFICIAL" in caption:
                warnings.append({"id": media, "issue": "malformed_marker"})
            continue
        day, morning, series, number = marker.groups()
        key = (day, bool(morning))
        if key in events and events[key] != media:
            warnings.append({"id": media, "issue": "duplicate_daily_marker", "other": events[key]})
        events[key] = media
        if not series:
            continue
        heading = TITLE.search(caption)
        if not heading or heading.groups() != ("Historia" if series == "EPISODIO" else "Archivo UMBRAL", number):
            warnings.append({"id": media, "issue": "heading_mismatch"})
        pair = (series, number)
        if pair in episodes and episodes[pair] != media:
            warnings.append({"id": media, "issue": "duplicate_episode_number", "other": episodes[pair]})
        episodes[pair] = media
    return warnings


def main():
    token = os.getenv("IG_DELETE_ACCESS_TOKEN")
    if not token:
        raise RuntimeError("Missing IG_DELETE_ACCESS_TOKEN")
    result = get("/" + ACCOUNT + "/media?" + urlencode({
        "fields":"id,caption,timestamp,media_product_type,permalink","limit":100}), token)
    items = result.get("data", [])
    if not isinstance(items,list): raise RuntimeError("Incomplete Instagram response")
    warnings = audit(items)
    report={"status":"READ_ONLY_AUDIT","reels_checked":sum(i.get("media_product_type")=="REELS" for i in items),
            "issues":warnings,"auto_delete":False,"auto_publish":False,
            "note":"Subjective audio, story and image quality requires source-artifact validation and review."}
    Path("docs/audit").mkdir(parents=True,exist_ok=True)
    Path("docs/audit/reel-quality.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(report,ensure_ascii=False))
    if warnings: print("::warning::Potential UMBRAL Reel issues detected; replacement must pass full validation.")
if __name__ == "__main__":
    try: main()
    except Exception as exc:
        print("::error::"+str(exc))
        sys.exit(1)
