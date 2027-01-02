"""Compile a model-written scene-first draft into the two existing editorial catalogs.

No network, secrets, scheduling or publishing. The caller must use a fresh main
snapshot and verify absence of remote pending/receipts and active slot edits
before committing the returned changes with a non-forced compare-and-swap.
"""
import argparse
import datetime as dt
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo
from scripts import caption_copy, scene_first, story_motion, jose_profile
from scripts.cinematic5 import validate as validate_cut
from scripts.storyboard import validate_storyboard
from scripts.story_format import validate_story_length
from scripts.editorial_preflight import inspect, SLOTS

ROOT = Path(__file__).resolve().parents[1]
def read(root, name):
    return json.loads((root/name).read_text(encoding="utf-8"))

def norm(s):
    return " ".join(unicodedata.normalize("NFC",s).casefold().split())

def shingles(s):
    words = re.findall(r"[^\W_]+", norm(s))
    return set(zip(words,words[1:],words[2:],words[3:]))

def seed(key, used):
    value = int(hashlib.sha256(key.encode()).hexdigest()[:7],16)
    while value in used:
        value += 1
    used.add(value)
    return value

def inventory(root, today):
    stories = {slot:read(root,path) for slot,path in SLOTS.items()}
    cuts = read(root,"cinematic5/scheduled.json")
    archive = set(read(root,"archive/trial-slots.json")["archive"])
    found=[]
    for n in range(1,8):
        day=(today+dt.timedelta(days=n)).isoformat()
        for slot in SLOTS:
            key=f"{day}_{slot}"
            rows=[s for s in stories[slot] if s.get("publish_date")==day]
            if not rows and key not in cuts:
                status="archive_review" if key in archive else "missing"
            else:
                status="occupied" if len(rows)==1 and key in cuts else "conflict"
                if status=="occupied" and jose_profile.required(day, rows[0]):
                    if rows[0].get("interactive"):
                        status="protected_interactive"
                    else:
                        try:
                            jose_profile.validate(rows[0]); jose_profile.validate(cuts[key])
                        except (ValueError, KeyError, TypeError):
                            status="jose_migration"
            found.append((key,status))
    return found

def compile_draft(draft, key, used):
    has_jose = "protagonist" in draft
    if has_jose and draft["protagonist"] != jose_profile.IDENTITY:
        raise ValueError("Unknown protagonist")
    if set(draft) - {"protagonist"} != {"title","hook","caption","place","object","lighting","beats","motion"}:
        raise ValueError("Unexpected draft fields")
    beats=draft["beats"]
    if len(beats)!=6:
        raise ValueError("Six scene beats required")
    # Require explicit cause -> effect chain; this checks linkage, not truth.
    stages=("anomaly","clue","test","consequence","decision","payoff")
    for i,b in enumerate(beats):
        if (set(b) - ({"show_object","reveal_cue","show_jose","character_framing"} if has_jose else {"show_object","reveal_cue"}) != {"stage","cause","effect","long","short","action","camera"}
                or b["stage"]!=stages[i] or type(b.get("show_object", True)) is not bool):
            raise ValueError("Invalid dramatic stage")
        if has_jose:
            visible = b.get("show_jose", False)
            framing = b.get("character_framing")
            if type(visible) is not bool or (visible and framing not in jose_profile.FRAMINGS) or (not visible and framing is not None):
                raise ValueError("José must have an intentional visible framing")
        if not b["cause"] or not b["effect"] or b["cause"]==b["effect"]:
            raise ValueError("Missing or circular causal beat")
        if i and b["cause"]!=beats[i-1]["effect"]:
            raise ValueError("Disconnected causal beat")
        if not all(b[k].endswith((".","?","!")) for k in ("short","long")):
            raise ValueError("Each beat must be complete sentences")
    if len({b["effect"] for b in beats})!=6:
        raise ValueError("Repeated causal result")
    # The same action, camera, fixed location, prop and lighting serve both versions.
    canon={"place":draft["place"],"object":draft["object"]}
    if has_jose:
        canon["jose"] = jose_profile.ANCHOR
    result=[]
    for variant in ("long","short"):
        shots=[]
        for b in beats:
            refs = ["place", "object"] if b.get("show_object", True) else ["place"]
            visible = has_jose and b.get("show_jose", False)
            if visible:
                refs.append("jose")
            prompt=", ".join([b["action"],b["camera"],*(canon[r] for r in refs),draft["lighting"],
                              "realistic horror film still, no text"])
            # Conservative authoring budget; actual tokenizer is checked at render.
            if len(prompt.split())>37 or len(prompt)>245:
                raise ValueError("Overloaded visual prompt")
            shots.append({"action":b["action"],"camera":b["camera"],"prompt":prompt,
                          "references":refs,"narration":b[variant],
                          **({"visible_cast":["jose"] if visible else [], "character_framing":b.get("character_framing")} if has_jose else {}),
                          **({"reveal_cue":b["reveal_cue"]} if variant=="long" and "reveal_cue" in b else {}),
                          **({"location":canon["place"],"lighting":draft["lighting"],
                              "emotion":"dread","framing":b["camera"],"wardrobe":"charcoal jacket, rust-orange shoulder, dark trousers" if visible else "not visible",
                              "characters":"José" if visible else "none visible","objects":canon["object"] if "object" in refs
                              else b["action"]} if variant=="short" else {})})
        story={"title":draft["title"],"hook":draft["hook"],"caption":draft["caption"],
               "narration":" ".join(b[variant] for b in beats),"scenes":[s["prompt"] for s in shots],
               "storyboard":{"version":1,"continuity":canon,"shots":shots},
               "image_seed_base":seed(key+variant,used),"editorial_engine":"causal-v1"}
        if has_jose:
            story["protagonist"]=jose_profile.IDENTITY
            story["storyboard"]["cast"]=["jose"]
            jose_profile.validate(story)
        if variant=="long":
            story.update(publish_date=key[:10],editorial_protocol="scene-first-v1",cover_scene_index=0)
            validate_story_length(story); scene_first.split(story); caption_copy.validate_copy(story)
        else:
            story.update(format="cinematic-5",episode_number=0); validate_cut(story)
        validate_storyboard(story);result.append(story)
    return result

def stage(root, key, draft, today, blocked=()):
    if dict(inventory(root,today)).get(key)!="missing" or key in blocked:
        raise ValueError("Slot occupied, protected, not future or reserved for Archive")
    day,slot=key.split("_")
    receipt=day+("_09" if slot=="09" else "")+".json"
    if any((root/"docs"/folder/receipt).exists() for folder in ("pending","published")):
        raise ValueError("Receipt or pending intent exists")
    catalogs={s:read(root,p) for s,p in SLOTS.items()}
    cuts=read(root,"cinematic5/scheduled.json"); index=read(root,"story_motion/index.json")
    history=[*catalogs["09"],*catalogs["21"],*read(root,"stories.archive.json")]
    used={s.get("image_seed_base") for s in [*history,*cuts.values()]}
    story,cut=compile_draft(draft,key,used)
    if jose_profile.required(day,story):
        jose_profile.validate_pair(story,cut)
        jose_profile.validate(story)
    for old in history:
        if norm(old["title"])==norm(story["title"]):
            raise ValueError("Reused title")
        a,b=shingles(old["narration"]),shingles(story["narration"])
        if a and b and len(a&b)/min(len(a),len(b))>=.18:
            raise ValueError("Excessive narrative overlap")
    motion=draft["motion"]
    if set(motion)!={"shot","cue","asset"} or type(motion["shot"]) is not int or not 1<=motion["shot"]<=6:
        raise ValueError("Invalid motion contract")
    i=motion["shot"]-1; asset=motion["asset"]
    if story.get("protagonist")==jose_profile.IDENTITY and "jose" not in story["storyboard"]["shots"][i].get("visible_cast",[]):
        raise ValueError("The new character motion must show José")
    if not re.fullmatch(r"[a-z0-9-]+\.mp4",asset):
        raise ValueError("Invalid motion filename")
    path=root/"story_motion/assets"/asset
    if not path.is_file() or path.is_symlink():raise ValueError("Missing original animation")
    story_motion._duration(path)
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    if any(x["sha256"]==digest or x["asset"]==asset for row in index.values() for x in row["clips"]):
        raise ValueError("Reused animation")
    index[story["title"]]={"version":1,"clips":[{"shot":i+1,"cue":motion["cue"],
      "action":story["storyboard"]["shots"][i]["action"],"asset":asset,"sha256":digest}]}
    # Validate in isolated staging when called from CLI; no Git publication here.
    catalogs[slot].append(story);cuts[key]=cut
    changes={SLOTS[slot]:catalogs[slot],"cinematic5/scheduled.json":cuts,"story_motion/index.json":index}
    old={p:(root/p).read_bytes() for p in changes}
    try:
        for p,data in changes.items():
            (root/p).write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        issues=inspect(dt.date.fromisoformat(day),1,(slot,),root=root)
        if issues:raise ValueError(str(issues))
        story_motion.identities(story,root)
    except BaseException:
        for p,data in old.items():(root/p).write_bytes(data)
        raise
    return changes

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=ROOT)
    p.add_argument("--today",type=dt.date.fromisoformat,default=dt.datetime.now(ZoneInfo("Europe/Madrid")).date())
    p.add_argument("--draft",type=Path);p.add_argument("--slot")
    args=p.parse_args()
    if args.draft:
        if not args.slot:p.error("--slot required")
        stage(args.root,args.slot,json.loads(args.draft.read_text()),args.today)
    else:
        print(json.dumps(inventory(args.root,args.today),ensure_ascii=False))
if __name__=="__main__":main()
