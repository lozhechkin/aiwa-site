# AIWA Video-as-Code Pipeline

All promotional and walkthrough videos for AIWA are maintained as versioned text assets in Git so demos stay in sync whenever CLI commands or modules evolve.

## Pipeline stages

1. **Declarative scripts (`videos/<slug>/script.json`):** Timed beats with spoken narration, headline, terminal snippet, and target aspect ratio (`16x9` for web/YouTube and `9x16` for Shorts/Reels).
2. **Reproducible terminal captures (`videos/<slug>/demo.tape`):** [Charmbracelet VHS](https://github.com/charmbracelet/vhs) scripts that run real `aiwa` and `modules/` commands inside a disposable temp workspace.
3. **Subtitles, storyboard render, poster & QA (`videos/render_video.py`):**
   - `validate` — checks pacing, schema, and zero leaked secrets;
   - `subtitles` — generates exact `.vtt` WebVTT captions;
   - `render` — renders flat matte Swiss-editorial `.mp4` + `.webp` poster + 9 QA frames using `ffmpeg`.
4. **Voiceover:** Live author narration (cleaned + Whisper-aligned) or Gemini API TTS muxed into the final `.mp4`, then uploaded to Cloudflare R2 and verified (`HTTP 200` + SHA-256) before linking from `src/index.html`.

## Quick commands

```bash
python3 videos/render_video.py validate videos/01-trailer/script.json
python3 videos/render_video.py subtitles videos/01-trailer/script.json --out /tmp/trailer.vtt
python3 videos/render_video.py render videos/01-trailer/script.json --out-dir /tmp/aiwa-video-out --format 16x9
```
