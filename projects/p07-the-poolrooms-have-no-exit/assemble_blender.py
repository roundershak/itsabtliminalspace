import json, shutil, subprocess, sys
from pathlib import Path
ROOT = Path('/home/user/itsabtliminalspace'); sys.path.insert(0, str(ROOT))
from edit.editor import render
pid = 'p07-the-poolrooms-have-no-exit'
B = ROOT / 'build' / pid; old = ROOT / 'exports' / pid / 'vertical_kokoro'; out = ROOT / 'exports' / pid / 'vertical_kokoro_blender'
out.mkdir(parents=True, exist_ok=True)
edl = B / 'edit_blender_resolved.json'; shutil.copy(ROOT / 'projects' / pid / 'edit_blender.json', edl)
vid = B / 'video_vertical_kokoro_blender.mp4'
print('picture', render(edl, vid))
fv = out / 'ThePoolroomsHaveNoExit_blender_vertical.mp4'
subprocess.run(['ffmpeg','-y','-v','error','-i',str(vid),'-i',str(old/'final_mix.wav'),'-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','192k','-shortest','-movflags','+faststart',str(fv)], check=True)
ass = ROOT / 'subtitles' / pid / f'{pid}_kokoro_vertical.ass'
subprocess.run(['ffmpeg','-y','-v','error','-i',str(fv),'-vf',f'ass={ass}:fontsdir=/usr/share/fonts','-c:v','libx264','-preset','medium','-crf','18','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',str(out/'ThePoolroomsHaveNoExit_blender_vertical_captioned.mp4')], check=True)
for f in ('final_mix.wav', f'{pid}_kokoro.srt', f'{pid}_kokoro_vertical.ass'):
    if (old / f).exists(): shutil.copy(old / f, out / f)
print('done', out)
