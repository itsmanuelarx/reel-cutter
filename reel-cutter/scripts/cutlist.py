#!/usr/bin/env python3
"""reel-cutter helper: turn "the lines I want to keep" into clean cut points.

Needs ffmpeg on the PATH. No other dependencies.

  cutlist.py audio    take.mov take.wav            # 16 kHz mono audio for transcription
  cutlist.py words    take.json                    # the transcript, one numbered line per segment (-w adds every word's time)
  cutlist.py pauses   take.wav                     # every pause in the audio: where a cut can go, and where nobody is speaking
  cutlist.py snap     take.wav picks.json -o edl.json
  cutlist.py preview  take.wav edl.json -o cut.wav # the cut as audio, to transcribe again and check
  cutlist.py export   take.mov edl.json -o cut.mp4 # only if you are not building in an editor
  cutlist.py selftest

picks.json is a list of [start, end] in seconds: the start of the first word and the
end of the last word of each line you keep, in the order they should play.
edl.json is {"ranges": [[in, out], ...], "total": seconds}: source in/out for each clip.
"""
import argparse, json, re, subprocess, sys, tempfile, os

PAD_IN, PAD_OUT = 0.10, 0.16   # breathing room kept before the first word and after the last
JOIN_GAP = 0.30                # two picks closer than this are one continuous clip, not a jump cut


def run(cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True)


def silences(wav, noise="-34dB", min_len=0.18):
    """[(start, end)] of every pause in the audio, from ffmpeg's silencedetect."""
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", wav, "-af", f"silencedetect=noise={noise}:d={min_len}",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    out, start = [], None
    for kind, val in re.findall(r"silence_(start|end): ([0-9.]+)", err):
        if kind == "start":
            start = float(val)
        elif start is not None:
            out.append((start, float(val)))
            start = None
    return out


def snap(picks, sil):
    """Move each pick's edges into the nearest pause so no word is clipped, then join neighbours.

    Whisper's word times are often 100 to 200 ms off. The pause either side of a line is
    where the real word boundary is, so the cut goes there, with a little air left in.

    A tiny sound inside a pause is deliberately NOT merged away: a quiet short word such as
    "If" looks exactly like a click, and half a second of spare air is a far smaller problem
    than a missing word. The clip lengths printed by `snap` show where air was left.
    """
    ranges = []
    for t0, t1 in picks:
        near_in = [e for _, e in sil if abs(e - t0) < 0.5]     # a pause that ends where the line starts
        near_out = [s for s, _ in sil if abs(s - t1) < 0.6]    # a pause that starts where the line ends
        a = min(near_in, key=lambda e: abs(e - t0)) - PAD_IN if near_in else t0 - 0.08
        b = min(near_out, key=lambda s: abs(s - t1)) + PAD_OUT if near_out else t1 + 0.15
        a = max(0.0, a)
        if ranges and a - ranges[-1][1] < JOIN_GAP and a >= ranges[-1][0]:
            ranges[-1][1] = b                                  # continuous speech: keep it as one clip
        else:
            ranges.append([a, b])
    ranges = [[round(a, 3), round(b, 3)] for a, b in ranges]
    return {"ranges": ranges, "total": round(sum(b - a for a, b in ranges), 2)}


def cmd_audio(a):
    run(["ffmpeg", "-v", "error", "-y", "-i", a.video, "-vn", "-ac", "1", "-ar", "16000", a.wav])


def cmd_words(a):
    for i, s in enumerate(json.load(open(a.transcript))["segments"]):
        print(f"{i:3d}  {s['start']:7.2f}-{s['end']:7.2f}  {s['text'].strip()}")
        if a.w:
            print("       " + "  ".join(f"{w['start']:.2f} {w['word'].strip()}" for w in s.get("words", [])))


def cmd_pauses(a):
    for s, e in silences(a.wav):
        print(f"{s:8.2f} to {e:8.2f}  ({e - s:.2f} s)")


def cmd_snap(a):
    edl = snap(json.load(open(a.picks)), silences(a.wav))
    json.dump(edl, open(a.out, "w"), indent=1)
    for i, (x, y) in enumerate(edl["ranges"]):
        print(f"clip {i + 1}: {x:8.2f} to {y:8.2f}  ({y - x:.2f} s)")
    print(f"{len(edl['ranges'])} clips, {edl['total']} s -> {a.out}")


def concat_filter(ranges, video):
    parts, labels = [], ""
    for i, (s, e) in enumerate(ranges):
        fade = f"afade=t=in:d=0.015,afade=t=out:st={e - s - 0.015:.3f}:d=0.015"   # 15 ms, so joins don't click
        parts.append(f"[0:a]atrim={s}:{e},asetpts=PTS-STARTPTS,{fade}[a{i}]")
        if video:
            parts.append(f"[0:v]trim={s}:{e},setpts=PTS-STARTPTS[v{i}]")
        labels += (f"[v{i}]" if video else "") + f"[a{i}]"
    return ";".join(parts) + f";{labels}concat=n={len(ranges)}:v={1 if video else 0}:a=1" + ("[v][a]" if video else "[a]")


def cmd_preview(a):
    r = json.load(open(a.edl))["ranges"]
    run(["ffmpeg", "-v", "error", "-y", "-i", a.wav, "-filter_complex", concat_filter(r, False), "-map", "[a]", a.out])


def cmd_export(a):
    r = json.load(open(a.edl))["ranges"]
    run(["ffmpeg", "-v", "error", "-y", "-i", a.video, "-filter_complex", concat_filter(r, True),
         "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-c:a", "aac", a.out])


def cmd_selftest(_):
    # 1 s tone, 0.5 s silence, 1 s tone, 0.5 s silence, 1 s tone. Keep tones 1 and 3 from sloppy picks.
    with tempfile.TemporaryDirectory() as d:
        wav = os.path.join(d, "t.wav")
        tone = "sine=frequency=440:duration=1"
        gap = "anullsrc=r=16000:cl=mono:d=0.5"
        run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", tone, "-f", "lavfi", "-i", gap, "-f", "lavfi", "-i", tone,
             "-f", "lavfi", "-i", gap, "-f", "lavfi", "-i", tone, "-filter_complex",
             "[0][1][2][3][4]concat=n=5:v=0:a=1", "-ar", "16000", wav])
        edl = snap([[0.12, 0.9], [3.1, 3.95]], silences(wav))   # deliberately off by about 100 ms
        (a0, b0), (a1, b1) = edl["ranges"]
        assert 1.0 < b0 < 1.5, f"first clip should end inside the first pause, got {b0}"
        assert 2.5 < a1 < 3.0, f"second clip should start inside the second pause, got {a1}"
        assert snap([[0.1, 1.0], [1.05, 2.0]], [])["ranges"] == [[0.02, 2.15]], "close picks should join into one clip"
    print("selftest ok")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, args in {"audio": ["video", "wav"], "words": ["transcript"], "pauses": ["wav"], "snap": ["wav", "picks"],
                       "preview": ["wav", "edl"], "export": ["video", "edl"], "selftest": []}.items():
        sp = sub.add_parser(name)
        for arg in args:
            sp.add_argument(arg)
        if name in ("snap", "preview", "export"):
            sp.add_argument("-o", "--out", required=True)
        if name == "words":
            sp.add_argument("-w", action="store_true", help="also print the start time of every word")
    a = p.parse_args()
    try:
        globals()[f"cmd_{a.cmd}"](a)
    except subprocess.CalledProcessError as e:
        sys.exit(f"ffmpeg failed: {e.stderr.strip()[-400:]}")
