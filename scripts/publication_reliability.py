"""Civil-slot policy and receipt-driven watchdog. No Meta writes here."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
from zoneinfo import ZoneInfo

MADRID = ZoneInfo("Europe/Madrid")
WORKFLOWS = {"09": "publish_morning.yml", "21": "publish_daily.yml"}
ACTIVE = {"queued", "pending", "in_progress", "requested", "waiting"}

def local(now=None):
    now = now or dt.datetime.now(MADRID)
    if now.tzinfo is None:
        raise ValueError("Aware clock required")
    return now.astimezone(MADRID)

def in_window(day, slot, now=None):
    now = local(now)
    if slot not in WORKFLOWS or dt.date.fromisoformat(day).isoformat() != day:
        raise ValueError("Invalid slot/date")
    if now.date().isoformat() != day:
        return False
    return (5 <= now.hour < 15) if slot == "09" else (17 <= now.hour < 24)

def due_slot(now=None):
    now = local(now)
    for slot in WORKFLOWS:
        target = now.replace(hour=int(slot), minute=0, second=0, microsecond=0)
        elapsed = (now-target).total_seconds()/60
        if elapsed >= 10 and in_window(now.date().isoformat(), slot, now):
            return slot, elapsed
    return None, None

def key_for(day, slot):
    return day + ("_09" if slot == "09" else "")

def verified(path, day, slot):
    if not path.exists():
        return False
    row = json.loads(path.read_text())
    return (row.get("date") == day and row.get("slot", slot) == slot
            and row.get("verification") == "published_media_read_back"
            and isinstance(row.get("instagram_media_id"), str)
            and row["instagram_media_id"].isdigit()
            and isinstance(row.get("permalink"), str)
            and row["permalink"].startswith("https://www.instagram.com/reel/"))

def morning_generation(now=None, root=Path(".")):
    """Generate only for the open Madrid morning slot; never roll over early."""
    now = local(now)
    day = now.date().isoformat()
    receipt = Path(root) / "docs/published" / (key_for(day, "09") + ".json")
    return day, now.hour < 15 and not verified(receipt, day, "09")


def gh_json(path):
    return json.loads(subprocess.check_output(["gh","api",path], text=True))

def push_slot(filenames):
    paths = set(filenames)
    morning = "ops/publish-morning-kick.txt" in paths
    evening = "ops/publish-kick.txt" in paths
    if morning and evening:
        raise ValueError("Ambiguous push: two official slots")
    return "09" if morning else "21" if evening else "none"

def event_push_slot():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    before, after = event["before"], event["after"]
    import re
    if not all(re.fullmatch("[a-f0-9]{40}", x) for x in (before,after)) or before == "0"*40:
        raise ValueError("Untrusted push commit range")
    repo = os.environ["GITHUB_REPOSITORY"]
    result = gh_json(f"repos/{repo}/compare/{before}...{after}")
    return push_slot(f["filename"] for f in result["files"])

def _actions_time(value):
    if not isinstance(value, str):
        return None
    try:
        clock = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        return local(clock) if clock.tzinfo is not None else None
    except ValueError:
        return None


def active_publisher(repo, slot, day, now=None):
    """Treat an active publishing *job*, not just a router, as a running publisher."""
    clock = local(now)
    workflow = WORKFLOWS[slot]
    backup = {"09": "publish_morning_backup.yml", "21": "publish_backup.yml"}[slot]
    legacy = {".github/workflows/" + name for name in (workflow, backup)}
    mixed = ".github/workflows/umbral3_hf_storage.yml"
    prefix = f"repos/{repo}/actions"
    rows = gh_json(f"{prefix}/runs?branch=main&per_page=100")["workflow_runs"]
    for run in rows:
        path = run.get("path", "").split("@")[0]
        if run.get("status") not in ACTIVE or path not in legacy | {mixed}:
            continue
        created = _actions_time(run.get("created_at"))
        if created is None or created.date().isoformat() != day:
            continue
        jobs = gh_json(f"{prefix}/runs/{run['id']}/jobs?filter=latest&per_page=100")["jobs"]
        for job in jobs:
            name = job.get("name", "").split(" / ")[-1]
            if job.get("status") not in ACTIVE:
                continue
            if path in legacy and name == "publicar":
                return True
            if path == mixed and name in ("live-owner-approved-release", "live-fallback"):
                # The shared workflow handles both slots. An active old morning
                # job must not blind the night watchdog (or the other way round).
                effective = _actions_time(job.get("started_at")) or created
                if in_window(day, slot, effective):
                    return True
        # A newly queued run may not have populated jobs yet. Let a matching
        # legacy router resolve briefly, but don't wait on it indefinitely.
        if (path in legacy and dt.timedelta(0) <= clock - created < dt.timedelta(minutes=8)
                and (not jobs or any(j.get("name", "").split(" / ")[-1] == "rollout"
                                    and j.get("status") in ACTIVE for j in jobs))):
            return True
    return False


def watchdog(now=None, root=Path(".")):
    now = local(now)
    slot, elapsed = due_slot(now)
    # Use the existing watchdog alarms proactively when a cron has gone missing.
    # This requests normal preparation only. Release still waits for the target.
    if slot is None and now.hour in (8, 20):
        slot = "09" if now.hour == 8 else "21"
        elapsed = now.minute - 60
    if slot is None:
        print("No civil publication due for watchdog")
        return
    day = now.date().isoformat()
    key = key_for(day, slot)
    receipt = root/"docs/published"/(key+".json")
    pending = root/"docs/pending"/(key+".json")
    if verified(receipt, day, slot):
        print(f"VERIFIED {key}: Meta receipt and permalink")
        return
    if receipt.exists():
        raise RuntimeError(f"UNVERIFIED receipt {key}; reconcile, do not republish blindly")
    if pending.exists():
        raise RuntimeError(f"AMBIGUOUS {key}; durable intent requires Meta readback")
    if elapsed < 0:
        from scripts.editorial_preflight import inspect
        if inspect(now.date(), 1, (slot,), root, require_cinematic=False):
            raise RuntimeError("No valid dated story for preventive preparation")
    repo = os.environ["GITHUB_REPOSITORY"]
    if active_publisher(repo, slot, day, now):
        print(f"UNCONFIRMED {key}: existing publisher active")
    else:
        subprocess.run(["gh","workflow","run",WORKFLOWS[slot],"--repo",repo,
                        "--ref","main","-f",f"recovery_day={day}"],check=True)
        print(f"UNCONFIRMED {key}: safe dated recovery dispatched")
    # A successful dispatch must never masquerade as publication.
    if elapsed >= 60:
        raise RuntimeError(f"OVERDUE {key}: no verified receipt after {int(elapsed)} min")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=("window","watchdog","push-slot","morning-generation"),required=True)
    p.add_argument("--date")
    p.add_argument("--slot",choices=tuple(WORKFLOWS))
    a=p.parse_args()
    if a.mode=="window":
        if not a.date or not a.slot:
            p.error("date and slot required")
        if not in_window(a.date,a.slot):
            raise SystemExit(1)
    elif a.mode == "morning-generation":
        day, render = morning_generation()
        print(f"date={day}\nrender={str(render).lower()}")
    elif a.mode == "push-slot":
        print(event_push_slot())
    else:
        watchdog()

if __name__=="__main__":
    main()
