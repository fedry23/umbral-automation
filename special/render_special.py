"""Private, isolated rendering of an unnumbered special. Never calls Instagram."""
import json,datetime as dt
from pathlib import Path
import render
from scripts.story_motion import identities
from scripts.storyboard import validate_storyboard
from scripts.story_format import validate_story_length
from scripts import scene_first, caption_copy
story=json.loads(Path("special/story.json").read_text())
assert story["special_preview"] and "publish_date" not in story
validate_storyboard(story);validate_story_length(story);scene_first.split(story);caption_copy.validate_copy(story)
assert identities(story)
render.render_story_media(story,Path("output-special"),dt.date(2026,12,28),"umbral-especial.mp4")
