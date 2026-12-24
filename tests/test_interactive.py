"""Simulated Meta reads and throwaway catalogues only."""
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import Mock, patch

import yaml
from scripts import premiere, ig_poll, publish_daily as pub, route_poll as route
from scripts.editorial_preflight import inspect
from scripts.cinematic5 import validate
from scripts.storyboard import validate_storyboard

DAY = "2026-12-21"
DATES = ["2026-12-20", "2026-12-25", "2026-12-28"]
UTC = timezone.utc
POSTED = datetime(2026, 12, 21, 20, tzinfo=UTC)
NOW = POSTED + timedelta(days=3, hours=1)
FIRST = premiere.script()
FIRST = {**FIRST, "publish_date":DAY, "interactive":{**FIRST["interactive"],"premiere":False}}
PAIR = ig_poll.options(FIRST)


def tally(a=.4, b=.6, n=5, **changes):
    return {**PAIR, "option_a_votes_percentage": a, "option_b_votes_percentage": b,
            "total_votes": n, "expiration_timestamp": int((NOW-timedelta(hours=1)).timestamp()), **changes}


class PollTests(unittest.TestCase):
    def test_native_options(self):
        self.assertEqual(set(PAIR), {"option_a", "option_b"})
        self.assertEqual(json.loads(ig_poll.attachment(FIRST)["poll_attachment"]), PAIR)
        self.assertEqual(ig_poll.attachment({}), {})
        for labels in (["B","b"], ["A"], ["A", "B" * 26], ["a","  "], None):
            with self.assertRaises(ValueError):
                ig_poll.attachment(dict(FIRST, interactive={**FIRST["interactive"],"options": labels}))

    def test_real_preparation_path_single_container(self):
        with tempfile.TemporaryDirectory() as out, ExitStack() as stack:
            row = dict(FIRST,episode_number=67,date=DAY)
            def mock(name,value):
                return stack.enter_context(patch.object(pub,name,return_value=value))
            stack.enter_context(patch.object(pub,"OUT", Path(out)))
            stack.enter_context(patch.object(pub,"SLOT", "21"))
            stack.enter_context(patch.dict("os.environ",{"UMBRAL_TEST_MODE":"","UMBRAL_DYNAMIC_EPISODES":"1"}))
            mock("slot_open",True); mock("publication_date_allowed",True); mock("test_release_allowed",False)
            mock("token_preflight",None); mock("check_episode",None);mock("already_published",None)
            mock("render_metadata",{});mock("intent_path",Path(out)/"no")
            mock("api", {"status_code":"FINISHED"})
            create=mock("create_container",{"id":"0123"})
            (Path(out)/"story_used.json").write_text(json.dumps(row))
            (Path(out)/"caption.txt").write_text(pub.caption_heading(row)+"\n"+row["caption"])
            pub.prepare(DAY, "https://example.test/clip.mp4")
            self.assertEqual(create.call_count,1)
            payload = create.call_args.args[1]
            self.assertEqual(json.loads(payload["poll_attachment"]),PAIR)
            self.assertTrue(payload["caption"].startswith(row["caption"].splitlines()[0]))
            self.assertTrue(route.load(Path(out)/"prepared.json")["poll_requested"])

    def test_poll_failure_cannot_undo_receipt(self):
        with tempfile.TemporaryDirectory() as out, patch.object(pub,"OUT",Path(out)), patch.object(pub,"api",return_value={
                "id":"22","media_product_type":"REELS","timestamp":POSTED.isoformat(),
                "permalink":"https://www.instagram.com/reel/trial/"}) as fake:
            pub.record_verified(DAY,"22",{"poll_requested":True,"poll_failure":True})
            receipt=route.load(Path(out)/"published.json")
            self.assertEqual(receipt["verification"],"published_media_read_back")
            self.assertEqual(receipt["poll_status"],"failed")
            self.assertTrue(all(c.args[0]=="GET" for c in fake.call_args_list))

    def test_majority_never_uses_draw(self):
        no=Mock(side_effect=AssertionError)
        for votes,letter in [(tally(),"B"), (tally(.6,.4),"A"),(tally(1,0,1),"A"),(tally(0,1,1),"B")]:
            for shape in [votes,{"data":votes},{"data":[votes]},
                          {"poll_attachment":votes},
                          {"poll_attachment":json.dumps(votes)},
                          {"data":[{"poll_attachment":votes}]}]:
                self.assertEqual(ig_poll.verdict(shape,PAIR,POSTED,NOW,no),(letter,"vote"))

    def test_ties_and_poll_not_expired(self):
        for votes in (tally(.5,.5,2), tally(0,0,0),tally(None,None,0)):
            for letter in "AB":
                pick=Mock(return_value=letter)
                self.assertIsNone(ig_poll.verdict(votes,PAIR,POSTED,POSTED,pick))
                self.assertEqual(ig_poll.verdict(votes,PAIR,POSTED,NOW,pick),(letter,"draw"))
                pick.assert_called_once_with("AB")

    def test_announced_snapshot_while_native_poll_is_open(self):
        count = POSTED + timedelta(days=2,minutes=20)
        no = Mock(side_effect=AssertionError)
        self.assertIsNone(ig_poll.verdict(tally(),PAIR,POSTED,count-timedelta(seconds=1),no,count_from=count))
        self.assertEqual(ig_poll.verdict(tally(),PAIR,POSTED,count,no,count_from=count),("B","vote"))
        with self.assertRaises(ValueError):
            ig_poll.verdict(tally(n=None),PAIR,POSTED,count,no,count_from=count)
        self.assertEqual(ig_poll.verdict(tally(0,0,0),PAIR,POSTED,count,lambda _: "A",count_from=count),("A","draw"))
        with self.assertRaises(ValueError):
            ig_poll.verdict(tally(),PAIR,POSTED,count,no,count_from=POSTED)

    def test_three_day_window_and_deadline(self):
        plan = route.load(Path("interactive/el-saco.json"))
        count = route.count_window(plan,DATES[1],DATES[2])
        self.assertEqual(count,datetime(2026,12,27,20,20,tzinfo=UTC))
        for target in ("2026-12-29","2026-12-26"):
            with self.assertRaises(ValueError):
                route.count_window(plan,DATES[1],target)
        with self.assertRaises(ValueError):
            route.count_window(dict(plan,count_after={}),DATES[1],DATES[2])

    def test_invalid_is_not_a_tie(self):
        invalid=[None,{},{"data":[]},{"error":{}},
            {"poll_attachment":None},{"poll_attachment":"not-json"},
            {"poll_attachment":{"error":{},**tally()}},
            {"poll_attachment":tally(),"option_a":PAIR["option_a"]},
            {"poll_attachment":{"option_a":PAIR["option_a"],"option_b":PAIR["option_b"]}},
            tally(n=None),tally(n=False),tally(n=-1),
            tally(.5,.5,3),tally(.6,.6,2),tally(0,0,2),tally(1,1,0),tally(None,None,8),
            tally(expiration_timestamp=0),tally(option_b="otro"),tally(option_c="C"),
            tally(expiration_timestamp=None),tally(.3,float("nan"),4)]
        for row in invalid:
            with self.subTest(row=row), self.assertRaises(ValueError):
                ig_poll.verdict(row,PAIR,POSTED,NOW,Mock(side_effect=AssertionError))

    def test_workflow_does_not_send_votes_or_publish(self):
        data=yaml.load(Path(".github/workflows/technical_evidence.yml").read_text(),Loader=yaml.BaseLoader)
        self.assertEqual(data["jobs"]["collect"]["permissions"]["contents"],"read")
        job=data["jobs"]["select-chapter"]
        self.assertTrue("github.ref == 'refs/heads/main'" in job["if"])
        self.assertEqual(job["concurrency"]["cancel-in-progress"],"false")
        self.assertNotIn("media_publish",str(job))
        self.assertNotIn("git add .",str(job))
        self.assertNotIn("force",str(job))
        self.assertNotIn("GET",str(job["steps"][-1]))


class Simulation(unittest.TestCase):
    def clone(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        for name in ("interactive/el-saco.json","cinematic5/scheduled.json","cinematic5/policy.json","stories.json","stories_morning.json"):
            (root/name).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(name,root/name)
        # Later production checkouts already contain a winner. Isolate that
        # evolving input so tomorrow's tests still start from an undecided state.
        plan=route.load(root/"interactive/el-saco.json")
        # Simulate the special launch followed by two ordinary December slots.
        shutil.copyfile("interactive/estreno.json",root/"interactive/estreno.json")
        stories=route.load(root/"stories.json")
        cuts=route.load(root/"cinematic5/scheduled.json")
        for day in DATES[1:]:
            scheduled=route.scheduled(stories,day)
            if scheduled.get("interactive",{}).get("id")==plan["id"]:
                plan["reserve"][day]=route.fingerprint(scheduled,cuts[day+"_21"])
        route.dump(root/"interactive/el-saco.json",plan)
        (root/"docs/published").mkdir(parents=True)
        return root

    def response(self, root, i, letter=None):
        day=DATES[i]
        if i==0:
            day=premiere.DAY
            story=premiere.script(root)
        else:
            story=route.scheduled(route.load(root/"stories.json"),day)
        posted = datetime(2026,12,25,20,tzinfo=UTC) if i else datetime(2026,12,20,22,44,tzinfo=UTC)
        row=dict(verification="published_media_read_back", title=story["title"], slot="especial" if not i else "21",
                 instagram_media_id=str(40+i),date=day, published_at=posted.isoformat(),
                 permalink="https://www.instagram.com/reel/fixture/")
        route.dump(root/("docs/published/"+(day if i else premiere.KEY)+".json"),row)
        vote=tally(0,0,0) if not letter else tally(int(letter=="A"),int(letter=="B"),1)
        vote["expiration_timestamp"]=int((posted+timedelta(days=3)).timestamp())
        return Mock(side_effect=[dict(id=pub.ACCOUNT,username="umbral.terror"),{**vote,**ig_poll.options(story)}])

    def test_all_paths_and_once_only(self):
        seen=set()
        for path in ("AA","AB","BA","BB"):
            root=self.clone()
            for i,letter in enumerate(path):
                now=NOW if not i else datetime(2026,12,27,20,20,tzinfo=UTC)
                read=self.response(root,i,letter if i else None)
                choose=Mock(return_value=letter)
                self.assertTrue(route.resolve(root,now,read,choose))
                self.assertEqual(choose.call_count,0 if i else 1)
                self.assertTrue(all(a.args[0]=='GET' for a in read.call_args_list))
                self.assertFalse(route.resolve(root,now,Mock(side_effect=AssertionError),Mock(side_effect=AssertionError)))
                record=route.load(root/("interactive/decisions/"+(DATES[i] if i else premiere.DAY)+".json"))
                expected_keys={"source","target","path","method"}
                if i:
                    expected_keys.update({"count_policy","counted_at"})
                    self.assertEqual(record["count_policy"],"announced_snapshot")
                self.assertEqual(set(record),expected_keys)
                self.assertEqual(record["path"],path[:i+1])
                target=DATES[i+1]
                story=route.scheduled(route.load(root/"stories.json"),target)
                self.assertEqual(story["interactive"]["path"],path[:i+1])
                self.assertEqual(bool(ig_poll.attachment(story)),i==0)
                self.assertIn("Desempate por sorteo" if not i else "Ganó la votación",story["caption"])
                validate(route.load(root/"cinematic5/scheduled.json")[target+"_21"])
                validate_storyboard(story)
                self.assertEqual(inspect(datetime.fromisoformat(target).date(),1,("21",),root=root),[])
            seen.add(story["title"])
        self.assertEqual(len(seen),4)

    def test_protect_prior_changes_attempts_and_missing_results(self):
        for problem in ("late","pending","published","edited","api","wrong account"):
            root=self.clone()
            read=self.response(root,0)
            if problem in ("pending","published"):
                dest=root/"docs"/problem
                dest.mkdir(exist_ok=True)
                route.dump(dest/(DATES[1]+".json"),{})
            if problem=="edited":
                rows=route.load(root/"stories.json")
                route.scheduled(rows,DATES[1])["title"]="Otra historia"
                route.dump(root/"stories.json",rows)
            if problem=="api":read=Mock(side_effect=RuntimeError)
            if problem=="wrong account":read=Mock(return_value=dict(id="1",username="test"))
            before=(root/"stories.json").read_bytes()
            with self.assertRaises((ValueError,RuntimeError)):
                route.resolve(root,NOW+timedelta(hours=7 if problem=="late" else 0),read,Mock(side_effect=AssertionError))
            self.assertEqual(before,(root/"stories.json").read_bytes())
            self.assertFalse((root/"interactive/decisions").exists())
