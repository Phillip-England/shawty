# Plan: Support Videos As Scene Media With Per-Clip Audio Mixing

## Goals
- Allow scenes to include both images and short video clips.
- Let users control per-video audio behavior (full, muted, or duck background).
- Keep the UI simple while exposing per-clip audio options.

## Scope
- Web UI + API + generation pipeline.
- Local filesystem media storage.
- No new external services.

## Requirements
- Accept video uploads (mp4, mov, webm, etc.) alongside images.
- Display video thumbnails/previews in the scene gallery.
- Per-video audio setting:
  - **Full**: video audio plays at normal volume with background track.
  - **Muted**: video audio removed.
  - **Duck**: video audio plays, background track reduced by a configurable amount.
- Persist per-video settings in scene metadata.
- Render final output with correct audio mixing behavior.

## Proposed Data Model
- Add a `scene.json` in each scene directory.
- Structure example:
  - `items`: ordered list of media entries (images and videos).
  - Each item includes:
    - `type`: `"image"` or `"video"`.
    - `filename`: stored file name.
    - `duration` (optional for images, required for video if not using full clip).
    - `audio_mode`: `"full" | "muted" | "duck"`.
    - `duck_db` (optional, default e.g. -12dB).
- Migration: if no `scene.json` exists, infer images from files and treat as image items.

## API Changes
- Accept video uploads in `/movies/<name>/scenes/<num>/images` or create a new `/media` endpoint.
- Add endpoints to:
  - Read/update `scene.json` for a scene.
  - Update per-item audio settings (PATCH by item id).
- Ensure delete operations remove both file and its metadata entry.

## UI Changes
- Scene gallery shows image and video items in a single list.
- Video items show a small badge (e.g. “video”) and a playback preview on hover.
- Each video item gets an inline dropdown for audio mode and a ducking slider when enabled.
- Keep drag-and-drop for ordering mixed media items.

## Generation Pipeline
- Update scene assembly to handle mixed media.
- For image items: same image-to-video logic as today.
- For video items: use ffmpeg to insert clip, preserve/mix audio based on `audio_mode`.
- Background audio mixing:
  - Full: mix video audio + background at normal background level.
  - Muted: strip video audio entirely.
  - Duck: apply sidechain/volume reduction to background during clip duration.
- Concatenate scene segments in order to produce final output.

## Implementation Steps
1. Add `scene.json` schema and helpers to read/write scene metadata.
2. Extend upload endpoints to accept videos and update scene metadata.
3. Update UI gallery to render video items and expose per-clip audio controls.
4. Implement API endpoints to update per-clip audio settings.
5. Update generator to build mixed-media timelines and apply audio mixing.
6. Add basic validation + error messages for unsupported formats.
7. Test workflows: upload videos, change audio modes, reorder items, generate output.

## Open Questions
- Which video formats do we officially support?
- Default `audio_mode` for newly uploaded videos?
- Default ducking level?
