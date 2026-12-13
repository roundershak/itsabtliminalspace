#!/bin/bash
# P07 "relax" cut - picture. Reuses the Blender/Cycles frames already rendered for P07 (no new 3D renders).
# Each shot is slowed ~1.75x with motion interpolation from the original 15 fps frames, warm soft grade,
# long dissolves, and the last shot dissolves back into the first frame so the Short loops without a black frame.
set -e
cd "$(dirname "$0")/../../.."
SRC=build/p07-the-poolrooms-have-no-exit/blender
B=build/p07-the-poolrooms-have-no-exit/relax; mkdir -p $B
FR=8.571   # 15 fps / 1.75
GRADE="eq=contrast=1.03:saturation=1.06:gamma=1.02,colorbalance=rs=0.01:bs=-0.01:rm=0.025:bm=-0.02:rh=0.03:gh=0.01:bh=-0.03,vignette=angle=PI/5.5:mode=forward,gblur=sigma=0.4,noise=alls=2:allf=t"
for s in hook surface_v2 still tunnel count; do
  [ -f $B/r_$s.mp4 ] && continue
  ffmpeg -y -v error -framerate $FR -i $SRC/frames_$s/%05d.png \
    -vf "minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,scale=1080:1920:flags=lanczos,$GRADE,format=yuv420p" \
    -c:v libx264 -crf 12 -preset slow $B/r_$s.mp4
done

# assemble: hook -> surface -> still -> tunnel (calm middle) -> count -> back to the first frame (loop). 1.5 s dissolves.
ffmpeg -y -v error -i $B/r_hook.mp4 -frames:v 1 -update 1 $B/first.png
ffmpeg -y -v error \
  -i $B/r_hook.mp4 -i $B/r_surface_v2.mp4 -i $B/r_still.mp4 -ss 1.0 -t 6.0 -i $B/r_tunnel.mp4 -i $B/r_count.mp4 -loop 1 -t 2.5 -framerate 30 -i $B/first.png \
  -filter_complex "\
[0:v]settb=1/30,setpts=PTS-STARTPTS,fps=30[a];[1:v]settb=1/30,setpts=PTS-STARTPTS,fps=30[b];[2:v]settb=1/30,setpts=PTS-STARTPTS,fps=30[c];\
[3:v]settb=1/30,setpts=PTS-STARTPTS,fps=30[d];[4:v]settb=1/30,setpts=PTS-STARTPTS,fps=30[e];[5:v]format=yuv420p,settb=1/30,setpts=PTS-STARTPTS,fps=30[f];\
[a][b]xfade=transition=fade:duration=1.5:offset=6.7[ab];\
[ab][c]xfade=transition=fade:duration=1.5:offset=9.533[abc];\
[abc][d]xfade=transition=fade:duration=1.5:offset=13.9[abcd];\
[abcd][e]xfade=transition=fade:duration=1.5:offset=18.4[abcde];\
[abcde][f]xfade=transition=fade:duration=1.5:offset=22.633,format=yuv420p[v]" \
  -map "[v]" -c:v libx264 -crf 12 -preset slow $B/picture_relax.mp4
