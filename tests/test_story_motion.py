import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from scripts import story_motion


class MotionTest(unittest.TestCase):
    def test_selects_exact_shot_and_rejects_replaced_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            store=root/'story_motion'
            (store/'assets').mkdir(parents=True)
            clip=store/'assets/example.mp4'
            clip.write_bytes(b'local-fixture')
            scene={"action":"One rope travels across a dark bench",
                   "narration":"Tiró de la cuerda. La cuerda se tensó sola."}
            shots=[scene.copy() for _ in range(6)]
            data={"Una cuerda":{"version":1,"clips":[{
                "shot":1,"cue":"La cuerda se tensó",
                "action":scene["action"],"asset":clip.name,
                "sha256":hashlib.sha256(clip.read_bytes()).hexdigest()}]}}
            (store/'index.json').write_text(json.dumps(data))
            row={"title":"Una cuerda"}
            self.assertEqual(story_motion.find_plan(row,shots,root),((0,"La cuerda se tensó",clip),))
            self.assertEqual(story_motion.find_plan(dict(row,series="archive"),shots,root),())
            with self.assertRaises(ValueError):
                story_motion.find_plan(row,[dict(scene,action="wrong"),*shots[1:]],root)
            clip.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                story_motion.find_plan(row,shots,root)

    def test_cue_across_subtitle_chunks(self):
        self.assertEqual(story_motion.cue_start("La cuerda se tensó", [
            (1,1.8,"Otro plano"),(3,3.8,"Tiró de ella."),
            (4,4.7,"La cuerda se"),(4.7,5.3,"tensó sola.")
        ],3,6),4)
        with self.assertRaises(ValueError):
            story_motion.cue_start("Nada coincide", [(3,4,"Otro texto")],3,6)

    def test_existing_index_matches_complete_scheduled_stories(self):
        root=story_motion.ROOT
        p=root/'story_motion/index.json'
        if not p.exists():self.skipTest('No motion catalog is configured')
        index=json.loads(p.read_text())
        rows={}
        for name in ('stories.json','stories_morning.json'):
            for row in json.loads((root/name).read_text()):
                if row.get('storyboard'):rows[row['title']]=row
        arc=json.loads((root/'interactive/el-saco.json').read_text())
        for row,_ in arc["branches"].values():rows[row['title']]=row
        for title in index:
            with self.subTest(title=title):
                row=rows[title]
                self.assertTrue(story_motion.find_plan(row,row['storyboard']['shots']))

    def test_action_inside_a_subtitle_and_across_a_pause(self):
        cues = [(4., 6., "Al fin cayó la"), (6.2, 7., "llave.")]
        self.assertAlmostEqual(story_motion.cue_start("cayó la llave", cues, 4, 7),
                               4 + 2 * len("Al fin ") / len("Al fin cayó la "))
        with self.assertRaises(ValueError):
            story_motion.cue_start("cayó", cues + [(7., 8., "Cayó.")], 4, 8)
        with self.assertRaises(ValueError):
            story_motion.cue_start("la llave", cues, 4, 6)

    def test_window_keeps_contact_and_release_inside_the_shot(self):
        start, end, frames = story_motion.window(1.02, 4.03, 3.02, 2.5, .4)
        self.assertLess(frames, 60)
        self.assertGreaterEqual(start, 1.02)
        self.assertLessEqual(end, 4.03)
        self.assertAlmostEqual((end-start)*24, frames)
        self.assertLess(abs(start + (end-start)*.4 - 3.02), 1/24)
        with self.assertRaises(ValueError):
            story_motion.window(0, .4, .1, 2.5, .2)

    def test_collection_and_branches_are_distinct_and_ordered(self):
        store = story_motion.ROOT / 'story_motion'
        index = json.loads((store/'index.json').read_text())
        register = json.loads((store/'editorial_21_29dec.json').read_text())
        routes = json.loads((store.parent/'interactive/el-saco.json').read_text())['branches']
        for route in ['A', 'B', 'AA', 'AB', 'BA', 'BB']:
            self.assertIn(routes[route][0]['title'], index)
        digests = set()
        for title, shot, cue, _, stem in register:
            clips = index[title]['clips']
            self.assertEqual([x['shot'] for x in clips], sorted({x['shot'] for x in clips}))
            spec, = [x for x in clips if x['shot'] == shot]
            self.assertEqual((spec['cue'], spec['asset']), (cue, stem+'.mp4'))
            self.assertNotIn(spec['sha256'], digests)
            digests.add(spec['sha256'])

    def test_short_opening_real_clip_gif_and_composite(self):
        from PIL import Image
        import render
        import subprocess
        arc = json.loads((story_motion.ROOT/'interactive/el-saco.json').read_text())
        story = arc['branches']['AB'][0]
        shots = story['storyboard']['shots']
        lead = 1.42
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            plan = story_motion.prepare(story, shots, [(.05, 1.32, story['hook'])],
                                        [5, 12, 20, 28, 36, 44, 52], out, lead=lead)
            (shot, clip, start, end, gif), = plan
            self.assertEqual((shot, start), (0, 0))
            self.assertLessEqual(end, lead)
            seconds = subprocess.check_output(['ffprobe','-v','error','-show_entries',
                         'stream=duration','-of','csv=p=0',str(clip)])
            self.assertAlmostEqual(float(seconds), end, places=4)
            with Image.open(gif) as pic:
                self.assertEqual(pic.info['loop'], 0)
                self.assertEqual(pic.size, (288, 512))
                self.assertGreater(pic.n_frames, 3)
                total = 0
                for i in range(pic.n_frames):
                    pic.seek(i)
                    pic.load()
                    total += pic.info['duration']
                self.assertLess(abs(total/1000-end), .09)
            render.write_subtitles([(0, lead, story['hook'])], out/'subtitles.ass')
            movie = out/'test.mp4'
            graph = '[0:v]null[pre_motion]' + render.motion_filters([(1, start, end)])
            subprocess.run(['ffmpeg','-v','error','-filter_complex_threads','1',
                            '-f','lavfi','-i','color=blue:size=720x1280:rate=24:duration=2',
                            '-i',str(clip),'-filter_complex',graph,'-map','[v]','-an',
                            '-c:v','libx264','-preset','ultrafast','-threads','2',str(movie)],
                           check=True, cwd=out)
            # Sample the start, last overlay frame and first fully blue frame.
            n = round(end*24)
            points = f"select='eq(n,0)+eq(n,{n-1})+eq(n,{n})',scale=1:1,format=rgb24"
            pixels = subprocess.check_output(['ffmpeg','-v','error','-i',str(movie),
                         '-vf',points,'-vsync','0','-f','rawvideo','-'])
            self.assertEqual(len(pixels), 9)
            self.assertTrue(pixels[2] < 210 and pixels[5] < 210 and pixels[8] > 230)
            story_motion.seal(story, out, movie)
            def check():
                return story_motion.verify(story, movie.name, lambda name: (out/name).read_bytes())
            self.assertIn(gif.name, check())
            record = out/'story_motion.json'
            meta = json.loads(record.read_text())
            meta['clips'][0]['cue'] = 'Otro movimiento'
            record.write_text(json.dumps(meta))
            with self.assertRaises(ValueError):
                check()
            meta['clips'][0]['cue'] = meta['identity'][0]['cue']
            record.write_text(json.dumps(meta))
            gif.write_bytes(b'GIF89a;')
            with self.assertRaises(ValueError):
                check()

    def test_caption_clearance_only_in_selected_body_shot(self):
        import render
        with tempfile.TemporaryDirectory() as d:
            ass = Path(d)/'captions.ass'
            render.write_subtitles([(0, 1, 'Apertura.'), (3, 5, 'Algo cae.'),
                                    (5, 6, 'Rebota.'), (6.2, 8, 'Silencio.')],
                                   ass, opening=True, upper_ranges=[(3, 6)])
            events = [line for line in ass.read_text().splitlines() if line.startswith('Dialogue:')]
            self.assertEqual([r'\an8\pos(355,150)' in line for line in events],
                             [False, True, True, False])

    def test_two_views_of_the_hall_share_the_cut_frame(self):
        import render
        vf = render.motion_filters([(1, 416/24, 476/24), (2, 650/24, 710/24)],
                                   {1:(348/24, 586/24), 2:(586/24, 831/24)})
        self.assertIn('start=68:stop_mode=clone:stop=110', vf)
        self.assertIn('gte(n,348)*lt(n,586)', vf)
        self.assertIn('gte(n,586)*lt(n,831)', vf)
        self.assertEqual(vf.count('ass=subtitles.ass'), 1)
        with self.assertRaises(ValueError):
            render.motion_filters([(1, 3, 5)], {1:(3, 4)})
