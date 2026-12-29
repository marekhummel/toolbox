# Toolbox

Standalone Python utilities for working with files, media and personal accounts.

## Setup

Install Python 3.14 and Poetry 2.2 or later. Run these commands from the repository root.

```bash
poetry env use 3.14
poetry install
poetry run python tools/yt_down/main.py --help
```

Run scripts from the root so relative paths resolve correctly. Review the paths and
options in each script first. Several scripts run immediately when imported, and
the scan editors can rename files or change metadata in place.

## Tools

| Script or directory | Purpose and prerequisites |
| --- | --- |
| [bookmarks.py](tools/bookmarks.py) | Read a Firefox bookmarks export. Set the input filename in the script. |
| [canteen.py](tools/canteen.py) | Look up canteen menus. |
| [gmail_attachments.py](tools/gmail_attachments.py) | Download attachments to `_out/gmail/`. Put the Google OAuth client file in `_creds/client_secret.json` before authorising access. |
| [img_scan_edit](tools/img_scan_edit/) | Crop, rename and edit dates and titles on scanned images. |
| [insta_saved.py](tools/insta_saved.py) | Download saved posts to `_out/instagram/` using a local Firefox session. |
| [merge_mp4.py](tools/merge_mp4.py) and [video_shrink.py](tools/video_shrink.py) | Merge audio and video or reduce video size. Install FFmpeg on your PATH. |
| [pdf_util.py](tools/pdf_util.py) | Manipulate PDFs and images. PDF rendering requires Poppler. |
| [ping](tools/ping/) | Log connectivity using the Windows ping command. |
| [validate_backup](tools/validate_backup/) | Cache file hashes and write duplicate reports in `_out/backup/`. The script currently stops after the duplicate check. |
| [yt_down](tools/yt_down/) | Download videos or playlists. Review the preset arguments in `main.py` before running. |

## Local files

Keep credentials and tokens in `_creds/` and downloads in `_out/`. Git ignores
both directories, the ping log and generated backup reports.

## Development

```bash
poetry run ruff check tools
poetry run mypy tools
```
