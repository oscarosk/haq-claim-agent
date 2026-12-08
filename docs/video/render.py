import json
import sys
import os
import subprocess
from pathlib import Path

V = Path("/home/claude/video")
A, P, S = V / "aud", V / "png", V / "scenes"
S.mkdir(exist_ok=True)
VOICE = Path("/home/claude/haq-claim-agent/data/voice")


def sh(*a):
    subprocess.run(a, check=True, capture_output=True)


def dur(f):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                                capture_output=True, text=True).stdout)


def audio(parts, out):
    """parts: list of (file or None for silence, seconds of silence)"""
    inputs, filt = [], []
    for i, (f, sil) in enumerate(parts):
        if f is None:
            inputs += ["-f", "lavfi", "-t", str(sil), "-i", "anullsrc=r=48000:cl=stereo"]
        else:
            inputs += ["-i", str(f)]
        filt.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo[a{i}]")
    cat = "".join(f"[a{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1[o]"
    sh("ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filt + [cat]), "-map", "[o]", "-c:a", "pcm_s16le", str(out))


sil = lambda s: (None, s)
SC = [
    ("01", ["s01"], [sil(0.6), (A / "s01.wav", 0), sil(0.9)]),
    ("02", ["s02"], [sil(0.3), (A / "s02.wav", 0), sil(0.5)]),
    ("03", ["s02b"], [sil(0.3), (VOICE / "vn1_elevenlabs_pratima.mp3", 0), sil(0.6)]),
    ("04", ["s03_0", "s03_1", "s03_2", "s03_3"], [sil(0.3), (A / "s03.wav", 0), sil(1.5)]),
    ("05", ["s04"], [sil(0.3), (A / "s04.wav", 0), sil(0.8)]),
    ("06", ["s05"], [sil(0.3), (A / "s05.wav", 0), sil(1.0)]),
    ("07", ["s06"], [sil(0.3), (A / "s06.wav", 0), sil(0.8)]),
    ("08", ["s07"], [sil(0.3), (A / "s07a.wav", 0), sil(0.4), (VOICE / "vn2_elevenlabs_ravi.mp3", 0), sil(0.4), (A / "s07b.wav", 0), sil(0.8)]),
    ("09", ["s08"], [sil(0.3), (VOICE / "vn3_elevenlabs_alok.mp3", 0), sil(0.4), (A / "s08.wav", 0), sil(0.8)]),
    ("09b", ["s08c"], [sil(0.3), (A / "s08c.wav", 0), sil(0.8)]),
    ("10", ["s09"], [sil(0.3), (A / "s09.wav", 0), sil(0.8)]),
    ("11", ["s10"], [sil(0.3), (A / "s10.wav", 0), sil(1.0)]),
    ("11b", ["s10b"], [sil(0.3), (A / "s10b.wav", 0), sil(1.0)]),
    ("12", ["s11"], [sil(0.3), (A / "s11.wav", 0), sil(2.5)]),
]
VENC = ["-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", "30"]
ONLY = sys.argv[1:]
for name, stills, parts in SC:
    if ONLY and name not in ONLY and (S / f"{name}.mp4").exists():
        continue
    wav = S / f"{name}.wav"
    audio(parts, wav)
    d = dur(wav)
    seg = d / len(stills)
    vids = []
    for k, st in enumerate(stills):
        fin = "fade=t=in:st=0:d=0.4," if k == 0 else ""
        fout = f",fade=t=out:st={seg - 0.4:.3f}:d=0.4" if k == len(stills) - 1 else ""
        v = S / f"{name}_{k}.mp4"
        sh("ffmpeg", "-y", "-framerate", "30", "-i", str(P / f"{st}.png"), "-vf",
           f"format=yuv420p,loop=-1:1,trim=duration={seg:.3f},{fin}setpts=PTS-STARTPTS{fout}", *VENC, str(v))
        vids.append(v)
    lst = S / f"{name}.txt"
    lst.write_text("".join(f"file '{v}'\n" for v in vids))
    tmp = S / f"{name}.tmp.mp4"
    sh("ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(wav), "-map", "0:v", "-map", "1:a",
       "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", str(tmp))
    os.replace(tmp, S / f"{name}.mp4")
    print(name, round(d, 1))
(S / "all.txt").write_text("".join(f"file '{S / (n + '.mp4')}'\n" for n, _, _ in SC))
tmp = V / "haq_demo.tmp.mp4"
sh("ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(S / "all.txt"), "-c", "copy", "-movflags", "+faststart", str(tmp))
os.replace(tmp, V / "haq_demo.mp4")
print("total", round(dur(V / "haq_demo.mp4"), 1))
