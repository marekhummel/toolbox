# Toolbox

Standalone Python utilities for working with files, media and personal accounts.

## Setup

Install Python 3.14 and Poetry 2.2 or later. Run these commands from the repository root.

```bash
poetry env use 3.14
poetry install
poetry run yt-down --help
```

Run commands from the repository root so relative paths resolve correctly.
Most commands still use the paths and settings in their scripts. Review these
before running a command, especially those that modify files in place.

## Commands

Prefix each command with `poetry run`.

| Command | Purpose and prerequisites |
| --- | --- |
| [bookmarks](toolbox/bookmarks.py) | Read a Firefox bookmarks export. Set the input filename in the script. |
| [canteen](toolbox/canteen.py) | Look up canteen menus. |
| [gmail-attachments](toolbox/gmail_attachments.py) | Download attachments to `_out/gmail/`. Put the Google OAuth client file in `_creds/client_secret.json` before authorising access. |
| [insta-saved](toolbox/insta_saved.py) | Download saved posts to `_out/instagram/` using a local Firefox session. |
| [merge-mp4](toolbox/merge_mp4.py) | Merge the configured batch of audio and video tracks. |
| [pdf-util](toolbox/pdf_util.py) | Assemble the configured PDFs from images. PDF rendering requires Poppler. |
| [toolbox-ping](toolbox/ping.py) | Log Windows ping timings to `_out/ping/log.txt`. |
| [validate-backup](toolbox/validate_backup.py) | Cache file hashes and write duplicate reports in `_out/backup/`. |
| [video-shrink DIRECTORY](toolbox/video_shrink.py) | Shrink MP4 files using FFmpeg. |
| [yt-down --help](toolbox/yt_down/) | Show video and playlist download options. |

The [scan editors](toolbox/img_scan_edit/) remain individual scripts. Check the
paths before running them as they can rename files or change metadata in place.

## Local files

Keep credentials and tokens in `_creds/` and downloads in `_out/`. Git ignores
both directories, the ping log and generated backup reports.

## Development

```bash
poetry run ruff check toolbox
poetry run mypy toolbox
```
