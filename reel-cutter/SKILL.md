---
name: reel-cutter
description: Cut a raw talking-head take into a clean edit. Use this whenever someone gives you a raw video where they talk to camera and asks you to cut it, clean it up, remove mistakes, stumbles, repeats, false starts or dead pauses, make a rough cut, or "edit my reel", even if they don't say "cut". Works from a word-level transcript, keeps the last clean take of every line, cuts only in the silence between words, checks the result by transcribing it again, then builds the cut as editable clips in Instagram's Edits desktop app (or exports a video file if there is no editor to build in).
---

# Reel cutter

Someone filmed themselves saying a script to camera. They stumbled, restarted lines and left pauses, the way everyone does. Your job is to hand back a cut where every line is said once, cleanly, and nothing sounds chopped. They stay in control: the cut is a draft for them to watch and adjust.

The whole method rests on one idea: **decide what to keep from the words, decide where to cut from the silence.** The transcript tells you which take of each line is the good one. The pauses in the audio tell you exactly where the cut can go without clipping a word.

## What you need

- The raw video.
- The script, if they have one. It tells you what they meant to say, which makes repeats and stumbles easy to spot. Without it, work from the transcript alone.
- `ffmpeg`, and a Whisper that gives word timestamps (`mlx_whisper` on Apple silicon, or `whisper`). If either is missing, say so and offer to install it. Don't try to cut without a transcript.

`scripts/cutlist.py`, in this skill's folder, does the mechanical parts. The commands below write it as `cutlist.py` for short: call it by its full path. Work in a new folder of your own next to the video, never inside the skill's folder, so the files you make don't end up mixed into the skill. Run `python3 <skill folder>/scripts/cutlist.py selftest` once if you want to confirm it works on this machine.

## The steps

### 1. Transcribe, word by word

```bash
python3 cutlist.py audio take.mov take.wav
mlx_whisper take.wav --model mlx-community/whisper-large-v3-turbo --word-timestamps True --output-format json --output-dir .
python3 cutlist.py words take.json        # add -w to see the time of every word
python3 cutlist.py pauses take.wav        # every real pause in the audio
```

(With the standard CLI: `whisper take.wav --model turbo --word_timestamps True --output_format json`.)

Read the numbered lines. Keep the raw video untouched from here on. Everything you make is a new file.

Treat the times as approximate. A line's start time often sits a little before the person really starts speaking, and across a long silence a segment's times can be badly wrong (a three second line shown as fifteen). The list of pauses is the ground truth for where sound is: if the transcript puts words inside a long pause, nobody said them.

### 2. Choose what stays

Go through the transcript against the script and pick, for each line, the take to keep:

- **A line said more than once: keep the last complete, clean version.** People restart a line because the earlier attempt went wrong, so the last full one is nearly always the one they meant. If the last one is cut short or stumbles and an earlier one is clean, take the earlier one.
- **Drop** abandoned starts ("I used to use..."), stumbles, filler said while thinking, anything in another language they slipped into, and the dead pause after a mistake.
- **Keep the pauses that carry meaning.** A breath before a big line is delivery, not a mistake.
- **Read the line before and after together.** A cut that removes the sentence a "that" or "this" points back to leaves the next line pointing at nothing. If the argument stops following, keep the sentence or tell the person.
- **Don't trust repeated text in a long silence.** Whisper sometimes invents the same phrase over and over where nobody is speaking, and gives it believable times. Check any suspicious take against the pauses list before you keep it.
- **A clean line that isn't in the script stays.** People improvise, and an improvised line said well is usually something they wanted. Keep it, and list it in your hand-back so they can decide. Drop off-script speech only when it is clearly not for the video (talking to themselves, a comment about the take).
- Check names, numbers and brand words against what you know they said. Transcription mishears them.

Write the keepers, in playing order, as `picks.json`: a list of `[start of the first word, end of the last word]` in seconds. Use the word times (`words -w`) when the take you want starts or ends in the middle of a transcript line.

```json
[[67.16, 72.58], [72.58, 89.78], [93.72, 102.12]]
```

### 3. Snap the cut points to silence

```bash
python3 cutlist.py snap take.wav picks.json -o edl.json
```

Whisper's word times are often a tenth or two of a second off, which is enough to clip a consonant. This moves each edge into the nearest real pause, leaves a little air around the line, and joins picks that are continuous speech so you don't create a jump cut where none is needed. `edl.json` now holds the source in and out of every clip.

If two lines run together with no pause at all, there is no clean place to cut between them. Keep both, or tell the person that line can't be separated.

### 4. Check it before anyone watches it

```bash
python3 cutlist.py preview take.wav edl.json -o cut.wav
```

Transcribe `cut.wav` the same way you transcribed the take, and read it as one piece. You can't hear the audio, so this is your ears: a clipped word shows up as a wrong or missing word, and a bad choice shows up as a sentence that doesn't follow. Fix the picks and snap again until the transcript of the cut reads the way the script does.

This check mishears too. A brand name spelt wrongly in both transcripts is the transcriber, not your cut, and it can still invent a few words in the silence at the very end. What you are looking for is a difference between the two: a word that was in the take and is gone or changed in the cut. Also look at the clip lengths `snap` printed. A clip that is much longer than its words take to say has dead air in it.

### 5. Build it where they can change it

**In Instagram's Edits desktop app** (when its tools are connected in this session): build the cut from the original file so every clip keeps its handles and the person can drag any cut longer or shorter.

1. Edits can only read files inside the Movies folder. Put the raw video there (a link is fine).
2. Make a new project, import the raw video to the media bin, then add it to the timeline once per range in `edl.json`, passing that range's in and out as the source in and out points.
3. Save the project and give it a name that says what it is.

Ask the app what tools it has before you start (tool names change between versions), and don't trim or re-encode the footage yourself for this route: the point is that the cut stays editable.

**With no editor connected:**

```bash
python3 cutlist.py export take.mov edl.json -o cut.mp4
```

This re-encodes frame-accurately with a 15 millisecond audio fade on each join so nothing clicks. Phone footage is often HDR and this export is standard range, so say that colours may look slightly different from the original.

### 6. Hand it back and stop

Tell them, plainly:

- how long the cut is and how many clips,
- every line you dropped and why (repeat, stumble, off script),
- anything you weren't sure about, especially a word you think the transcript misheard or a join with no real pause,
- that you checked the joins by transcript and they should listen to each one.

Then wait. Text, captions, photos and music go on only after they have watched the cut and said it's right, because every later layer is timed to it and a change to the cut afterwards means redoing them.

## Things that are never worth doing

- **Speeding their voice up** to hide a cut or save a second. It always sounds wrong. If the video feels long, it has too many words, not too slow a delivery.
- **Cutting in the middle of a word**, or inside a phrase said in one breath.
- **Dissolves between cuts.** On a talking head a dissolve shows two faces at once. A plain cut is cleaner.
- **Deleting or overwriting the raw take.**
