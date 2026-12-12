<p align="center">
  <img src="assets/icon.png" width="96" height="96" alt="YouTube Transcript Extractor icon">
</p>

<h1 align="center">YouTube Transcript Extractor</h1>

<p align="center">
  Save the existing captions of YouTube videos as clean, readable
  <strong>Markdown</strong> and <strong>plain text</strong> files — with no API key
  and no audio or video downloads.
</p>

---

Downloads the captions that YouTube already provides (manual or auto-generated)
for one or more videos and writes each one as a `.md` file and a `.txt` file with
`[MM:SS]` timestamps, readable paragraphs, and a short metadata header.

## Why this exists

I built this for my own workflow. I kept grabbing YouTube transcripts, converting
them to Markdown, and feeding them to an AI agent so it could summarize the video
from the text instead of me watching the whole thing. Doing that by hand was slow
and inconsistent, so this tool automates it: paste a URL, get a clean `.md` file
(plus `.txt`) that is ready to upload to ChatGPT, Claude, or any other assistant.

That is also why Markdown is the primary format. It keeps the title, metadata, and
timestamps as structure, which assistants and editors understand better than one
long wall of text. The `.txt` file is generated from the same transcript for
anything that expects plain text.

## Features

- **No API key, no sign-in** — uses YouTube's public caption data.
- **Readable output** — caption cues are merged into paragraphs instead of one line per cue.
- **Markdown + TXT** — the Markdown file includes front matter; the text file is easy to paste anywhere.
- **Batch friendly** — pass as many video URLs as you like on one command line.
- **Language priority** — ask for `ar,en`, for example, and it picks the best available transcript.
- **Desktop app included** — the same extractor with a simple window, identical output.
- **Standalone Windows build** — a single `.exe` for people who do not have Python.
- **Cross-platform** — Windows, macOS, and Linux.

## Requirements

- Python **3.10 or newer** (tested on 3.13) — only needed when running from source
- Internet access
- Tkinter for the desktop app (included with the official Windows and macOS
  Python installers; on Linux install `python3-tk`)

## Standalone Windows app (no Python needed)

The easiest way to share the tool is the single-file build, published on the
[Releases page](https://github.com/Alialaa122/youtube-transcript-extractor/releases/latest):

```text
YouTube Transcript Extractor.exe
```

Download that one file, or build it yourself (see [Development](#development)).
GitHub lists the asset as `YouTube.Transcript.Extractor.exe` because it replaces
spaces with dots. Give it to someone and they can double-click it. It contains Python,
Tkinter, and every dependency — no installation and no terminal. The app saves
transcripts into a `transcripts` folder next to the executable, and the output
is identical to the command-line version.

The build is about **15 MB**. It is not code-signed, so Windows SmartScreen may
show an "Unknown publisher" warning on first launch; choose **More info → Run
anyway**. The `.exe` is attached to the
[Releases page](https://github.com/Alialaa122/youtube-transcript-extractor/releases)
rather than committed to the repository.

## Install from source

Clone the repository, then open a terminal in the project folder.

### Windows

Double-click **`install.bat`**. It creates a `.venv` folder and installs the
dependencies. Then double-click **`Run GUI.bat`** to start the app.

For the command line:

```powershell
.\.venv\Scripts\python.exe extract.py https://youtu.be/VIDEO_ID
```

### macOS

```bash
chmod +x install.sh run-gui.sh
./install.sh
./run-gui.sh
```

On macOS you can also double-click **`Run GUI.command`** after installing. If
Finder refuses to open it, run `chmod +x "Run GUI.command" run-gui.sh` once.

### Linux

```bash
chmod +x install.sh run-gui.sh
./install.sh
./run-gui.sh
```

### Manual install

If you prefer to set things up yourself:

```bash
python3 -m venv .venv

# macOS / Linux
.venv/bin/python -m pip install -r requirements.txt

# Windows PowerShell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The command-line extractor only needs `youtube-transcript-api`. The desktop app
also uses `customtkinter` and `pillow`, both listed in `requirements.txt`.

## Desktop app

![The desktop app window](assets/screenshot.png)

Start it with **`Run GUI.bat`** (Windows), **`Run GUI.command`** (macOS), or
`./run-gui.sh` (Linux/macOS). You can also run `python gui.py` directly.

Paste one or more links (one per line, or separated by spaces or commas), choose
the output folder and format, then press **Extract transcripts** (or
`Ctrl+Enter`). The log shows progress and the exact paths that were saved.

- **List languages** shows which captions a video offers without saving anything.
- **Open output folder** opens the destination in your file manager.
- **Skip timestamps** removes the `[MM:SS]` prefixes.
- **Overwrite existing files** replaces a previous run instead of adding ` (2)`.
- **Proxy** is optional and only needed on networks that YouTube blocks.

The GUI does not change the extractor at all: it builds the same command-line
arguments and calls the same code, so files are identical either way.

## Command line

```bash
python extract.py <url> [<url> ...]
```

Examples:

```bash
# One video, both .md and .txt in ./transcripts
python extract.py https://www.youtube.com/watch?v=dQw4w9WgXcQ

# Several videos into a custom folder
python extract.py https://youtu.be/ID1 https://youtu.be/ID2 -o notes

# Markdown only, no timestamps
python extract.py https://youtu.be/ID -f md --no-timestamps

# Prefer Arabic, fall back to English
python extract.py https://youtu.be/ID -l ar,en

# See which transcripts a video offers
python extract.py https://youtu.be/ID --list-languages

# Start a new paragraph after 4 seconds of silence
python extract.py https://youtu.be/ID --gap 4
```

You can also pass a bare 11-character video ID. On Windows, use
`.\.venv\Scripts\python.exe` instead of `python` if the environment is not
activated.

### Options

| Option | Default | Meaning |
| --- | --- | --- |
| `-o, --out DIR` | `transcripts` | Output folder (created automatically) |
| `-f, --format` | `both` | `md`, `txt`, or `both` |
| `-l, --lang CODES` | `en` | Comma-separated language codes, in priority order |
| `--no-timestamps` | off | Remove `[MM:SS]` prefixes |
| `--gap SECONDS` | `2.0` | Silence that starts a new paragraph |
| `--list-languages` | off | Show available transcripts and exit |
| `--overwrite` | off | Replace existing files instead of adding ` (2)` |
| `--proxy URL` | none | HTTP(S) proxy for blocked networks |
| `-v, --verbose` | off | Print full tracebacks on errors |

### Supported links

`youtube.com/watch?v=…`, `youtu.be/…`, `youtube.com/shorts/…`,
`youtube.com/embed/…`, `youtube.com/live/…`, `music.youtube.com/…`, and bare
video IDs. Playlist links are intentionally rejected — extract one video at a
time by passing its individual URL.

## Output

Each video produces two files named after the title plus the video ID:

```text
transcripts/
├── rick-astley-never-gonna-give-you-up-official-video-4k-dQw4w9WgXcQ.md
└── rick-astley-never-gonna-give-you-up-official-video-4k-dQw4w9WgXcQ.txt
```

The Markdown file starts with front matter (title, channel, URL, video ID,
duration, language, retrieval date), followed by the transcript:

```markdown
---
title: "Video Title"
channel: "Channel Name"
url: https://www.youtube.com/watch?v=VIDEO_ID
video_id: VIDEO_ID
duration: 12:34
language: "English (auto-generated)"
retrieved: 2026-12-12
---

# Video Title

[Watch on YouTube](https://www.youtube.com/watch?v=VIDEO_ID) · Channel Name · 12:34

## Transcript

[00:00] Opening paragraph text...

[00:47] Next paragraph...
```

Paragraphs break on pauses longer than `--gap`, at sentence ends once a
paragraph reaches about 700 characters / 90 words, or at a hard cap near 1000
characters. Timestamps switch to `H:MM:SS` past one hour. Caption cues are
cleaned (extra spaces and repeated whitespace removed) and merged, so the result
reads like normal prose.

## Troubleshooting

- **`Captions are disabled for this video.`** The uploader turned off captions
  and YouTube has no automatic ones. This tool does not transcribe audio, so the
  video cannot be extracted.
- **`YouTube is blocking requests from your IP.`** YouTube rate-limits some
  networks. Wait a while, or pass `--proxy`.
- **`No transcript found in the requested language.`** Run with
  `--list-languages` to see what exists. If your preferred language is missing,
  the tool automatically falls back to the first available transcript and prints
  a `note:` saying so.
- **Age-restricted, private, members-only, or region-blocked videos** cannot be
  fetched without a signed-in YouTube session.
- **Playlist links** are not supported. Pass individual video URLs.
- **Missing title or channel** means YouTube's metadata endpoint failed; the
  transcript is still saved using the video ID as the filename.
- **The GUI does not open.** Run `install.bat` / `./install.sh` first, then try
  `python gui.py` in a terminal to see the error message.

## Privacy and limitations

- The tool reads publicly available caption data. It does **not** download
  video, audio, thumbnails, or comments, and it does not require an account.
- Transcripts belong to their creators. Respect copyright and YouTube's Terms of
  Service when you store or share them.
- This project is not affiliated with or endorsed by YouTube.
- Only videos that already have captions can be extracted. Audio transcription
  (Whisper and similar tools) is deliberately out of scope.

## Development

Run the offline tests with:

```bash
python -m unittest discover -s tests -v
```

Build a standalone app for the current operating system:

```bash
# Windows
build_exe.bat

# macOS / Linux
./build_exe.sh
```

The build uses PyInstaller and writes the result to `dist/`. Build on the
operating system you want to target: a Windows `.exe` has to be built on
Windows, a macOS `.app` on macOS, and a Linux binary on Linux.

If you prefer the commands manually:

```bash
python -m pip install -r requirements-build.txt
python build_exe.py
```

Project layout:

```text
extract.py             command-line entry point and batch workflow
youtube.py             URL parsing, metadata lookup, transcript retrieval
formatting.py          paragraph building and Markdown/TXT rendering
gui.py                 desktop front end (customtkinter)
build_exe.py           PyInstaller build script
assets/                application icons and screenshot
tests/                 offline unit tests
install.bat            Windows installer
install.sh             macOS/Linux installer
Run GUI.bat            Windows launcher
Run GUI.command        macOS launcher
run-gui.sh             macOS/Linux launcher
build_exe.bat          Windows standalone build
build_exe.sh           macOS/Linux standalone build
requirements-build.txt build-only packages (PyInstaller)
```

The repository lives at
https://github.com/Alialaa122/youtube-transcript-extractor. The included
`.gitignore` keeps `.venv/`, generated transcripts, caches, and local comparison
material out of version control.

## Contributing

Issues and pull requests are welcome. If you change the extractor, run the
offline test suite first:

```bash
python -m unittest discover -s tests -v
```

## Acknowledgements

- [youtube-transcript-api](https://github.com/jdepoix/youtube-transcript-api)
  for reading YouTube's caption data.
- [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) for the
  rounded desktop widgets.

## License

[MIT](LICENSE)
