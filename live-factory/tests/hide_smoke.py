"""The "hide" field: a box on the picture between two times is covered in the cut, nothing else changes. No network."""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np

from live_factory import media, pipeline, precheck

FAILS = []


def check(what, ok):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


tmp = tempfile.mkdtemp()
src, dst = os.path.join(tmp, "src.mp4"), os.path.join(tmp, "cut.mp4")
# a grey slide with a white "email" box at x 0.25-0.5, y 0.5-0.6
subprocess.run([media.tool("ffmpeg"), "-v", "error", "-y", "-f", "lavfi", "-i", "color=0x404040:s=640x360:r=30:d=8",
                "-f", "lavfi", "-i", "sine=440:d=8", "-vf", "drawbox=x=160:y=180:w=160:h=36:color=white:t=fill",
                "-pix_fmt", "yuv420p", "-c:a", "aac", src], check=True)
hide = pipeline.Run.hidden({"hide": [{"from": "0:00:03", "to": 5, "box": [0.22, 0.46, 0.31, 0.18]}]},
                           {"rec": "r1", "start": 1.0, "end": 7.0})
check("recording time becomes clip time", hide == [{"box": [0.22, 0.46, 0.31, 0.18], "t0": 2.0, "t1": 4.0}])
media.cut([(src, 1.0, 7.0, {"hide": hide})], dst)
f = lambda t: precheck._frame(dst, t, 640, 360)
box = lambda fr: float(np.asarray(fr)[185:210, 170:310].mean())
check("covered between the times", box(f(3.0)) < 90)
check("shown before and after", box(f(1.0)) > 220 and box(f(5.0)) > 220)
check("the rest is untouched", abs(float(np.asarray(f(3.0))[20:100].mean()) - float(np.asarray(f(1.0))[20:100].mean())) < 2)
z = media.hide_filters([{"box": [0.5, 0.5, 0.1, 0.1], "t0": 0, "t1": 1}], 1920, 1080, 1920, 1080, (960, 540, 480, 270))
check("moves with the zoom on boxed slides", z and z[0].startswith("delogo=x=960:y=540:w=384:h=216"))
print("all good" if not FAILS else "FAILED: " + ", ".join(FAILS))
sys.exit(bool(FAILS))
