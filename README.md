# Reel cutter, a Claude skill

This is how I get Claude to cut my talking-head videos. You give it your raw take, mistakes and all, and it gives you back a clean cut you can still change.

It follows the cutting rules I use on my own reels:

- It writes down every word you said and when you said it.
- When you say a line more than once, it keeps the last clean version.
- It cuts in the silence between words, never in the middle of one.
- It keeps the pauses that mean something.
- It never speeds your voice up.
- It checks its own cut before you see it, then stops so you can watch it.

If you use Instagram's Edits app on a Mac, it builds the cut there as normal clips, so you can drag any cut longer or shorter. If you don't, it exports a video file.

## What you need

- Claude Code, or the Code tab in the Claude desktop app. The normal chat can't run this.
- `ffmpeg` and Whisper on your computer. If you don't have them, ask Claude to install them for you.

## Install it

1. Download this repo (the green Code button, then Download ZIP) and unzip it.
2. Inside the folder you unzipped there is another folder called `reel-cutter`. That inner one is the skill. Move it into your Claude skills folder: `~/.claude/skills/`
3. Start a new session and say: "Cut this video for me", with your raw video and your script.

## It's not perfect

Check every cut. Sometimes it keeps the wrong take or clips a word, and you fix that yourself in a few seconds. It still takes me far less time than cutting from zero.

Made by Manuela, [@itsmanuelarx](https://www.instagram.com/itsmanuelarx)
