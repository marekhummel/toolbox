import os
import re
import sys
from argparse import ArgumentParser, Namespace
from configparser import ConfigParser
from pathlib import Path
from typing import Never
from urllib.parse import parse_qs, urlsplit

from gallery_dl import config, job, output
from yt_dlp import YoutubeDL
from yt_dlp.postprocessor.common import PostProcessor


def firefox() -> str | None:
    user = os.getenv("USERNAME") or os.getenv("USER")
    root = Path(f"/mnt/c/Users/{user}/AppData/Roaming/Mozilla/Firefox")
    profiles = ConfigParser()
    profiles.read(root / "profiles.ini")
    for section in profiles.sections():
        if section.startswith("Install") and "Default" in profiles[section]:
            return str(root / profiles[section]["Default"])
    return None


class YouTubeOutput(PostProcessor):
    def run(self, information):
        display = output.select()
        filepath = information.get("filepath")
        if not isinstance(filepath, str):
            raise TypeError("Missing YouTube output path")
        path = os.path.relpath(filepath)
        if information.get("__real_download", True):
            display.success(path)
        else:
            display.skip(path)
        return [], information


def download_youtube(args: Namespace, folder: Path, browser: str | None) -> Never:
    url = args.video or args.playlist
    if not url.startswith(("https://", "http://")):
        endpoint = "watch?v=" if args.video else "playlist?list="
        url = f"https://www.youtube.com/{endpoint}{url}"
    if args.playlist:
        playlist_id = parse_qs(urlsplit(url).query).get("list", [""])[0]
        if not re.fullmatch(r"[\w-]+", playlist_id):
            raise SystemExit("Expected a YouTube playlist ID or URL containing list=.")
        folder /= playlist_id

    options: dict[str, object] = {
        "cookiesfrombrowser": ("firefox", browser) if browser else ("firefox",),
        "overwrites": False,
        "noplaylist": bool(args.video),
        "paths": {"home": str(args.output or folder)},
        "ignoreerrors": bool(args.playlist),
        "quiet": True,
        "noprogress": True,
    }
    deno = Path(sys.prefix) / "bin/deno"
    if deno.is_file():
        options["js_runtimes"] = {"deno": {"path": str(deno)}}
    if args.audio_only:
        options["format"] = "bestaudio/best"
        options["postprocessors"] = [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "320"}
        ]
    else:
        options["format"] = "bestvideo+bestaudio/best"
        options["merge_output_format"] = "mp4"
        options["postprocessors"] = [{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}]
    if args.ignore:
        options["rejecttitle"] = f"^{args.ignore}"
    # yt-dlp accepts a regex for rejecttitle despite its boolean type stub.
    with YoutubeDL(options) as client:  # pyright: ignore[reportArgumentType]
        client.add_post_processor(YouTubeOutput(client), when="after_move")
        raise SystemExit(client.download([url]))


type Posts = dict[int, tuple[dict, list[tuple[str, dict]]]]


class XPosts(job.DownloadJob):
    def __init__(
        self, url: str, bookmarks: Posts | None = None, folder: Path | None = None
    ) -> None:
        super().__init__(url)
        self.posts: Posts = {}
        self.bookmarks = bookmarks
        self.folder = folder

    def handle_finalize(self) -> None:
        if self.bookmarks and self.folder is not None:
            self.save_thread(self.bookmarks, self.folder)
        super().handle_finalize()

    def handle_directory(self, kwdict: dict) -> None:
        self.files: list[tuple[str, dict]] = []
        self.posts[kwdict["tweet_id"]] = (kwdict, self.files)

    def handle_url(self, url: str, kwdict: dict) -> None:
        self.files.append((url, kwdict))

    def save_thread(self, bookmarks: Posts, folder: Path) -> None:
        date = min(post["date_bookmarked"] for post, _ in bookmarks.values())
        author = bookmarks[min(bookmarks)][0]["author"]["id"]
        posts = bookmarks.copy()
        for tid, (post, files) in self.posts.items():
            if post["author"]["id"] == author:
                posts[tid] = (post, files)

        # Post IDs increase over time. Walk backwards to ancestors, then forwards to replies.
        selected = set(bookmarks)
        for tid in sorted(posts, reverse=True):
            parent = posts[tid][0]["reply_id"]
            if tid in selected and parent in posts:
                selected.add(parent)

        lines = []
        for tid in sorted(posts):
            post, files = posts[tid]
            if tid not in selected and post["reply_id"] not in selected:
                continue
            selected.add(tid)
            if post["content"]:
                lines.append(post["content"])
            if files:
                super().handle_directory(post)
                for url, media in files:
                    media["date_bookmarked"] = date
                    super().handle_url(url, media)

        path = folder / f"{date:%Y-%m-%d}_{min(selected)}.txt"
        path.write_text("\n--------------------\n".join(lines) + "\n", encoding="utf-8")


def download_x(folder: Path, browser: str | None) -> Never:
    config.setg("cookies", ["firefox", browser])
    config.setg("base-directory", str(folder))
    config.setg("directory", ())
    config.setg("text-tweets", True)
    config.setg("conversations", True)
    config.setg("filename", "{date_bookmarked:%Y-%m-%d}_{tweet_id}_{num}.{extension}")
    folder.mkdir(parents=True, exist_ok=True)
    bookmarks = XPosts("https://x.com/i/bookmarks")
    status = bookmarks.run()
    threads: dict[tuple[int, int], Posts] = {}
    for tid, (post, files) in bookmarks.posts.items():
        key = (post["conversation_id"] or tid, post["author"]["id"])
        threads.setdefault(key, {})[tid] = (post, files)

    for posts in threads.values():
        thread = XPosts(f"https://x.com/i/status/{min(posts)}", posts, folder)
        status |= thread.run()
    raise SystemExit(status)


def download_instagram(folder: Path, browser: str | None) -> Never:
    config.setg("cookies", ["firefox", browser])
    config.setg("base-directory", str(folder))
    config.setg("directory", ())
    config.setg("filename", "{post_date:%Y-%m-%d}_{sidecar_media_id:?/_/}{media_id}.{extension}")
    raise SystemExit(job.DownloadJob("https://www.instagram.com/me/saved/").run())


def main() -> None:
    parser = ArgumentParser()
    platforms = parser.add_subparsers(dest="platform", required=True)
    platforms.add_parser("instagram", help="Download saved posts")
    platforms.add_parser("x", help="Download bookmarks")
    youtube = platforms.add_parser("youtube")
    source = youtube.add_mutually_exclusive_group(required=True)
    source.add_argument("-v", "--video", help="Video ID or URL")
    source.add_argument("-p", "--playlist", help="Playlist ID or URL")
    youtube.add_argument("-i", "--ignore", help="Skip titles matching this regular expression")
    youtube.add_argument("-o", "--output", type=Path)
    youtube.add_argument(
        "-a", "--audio-only", action="store_true", help="Save audio as 320 kbps MP3"
    )
    args = parser.parse_args()
    folder = Path("_out/socialmedia") / args.platform
    browser = firefox()
    match args.platform:
        case "youtube":
            download_youtube(args, folder, browser)
        case "x":
            download_x(folder, browser)
        case "instagram":
            download_instagram(folder, browser)


if __name__ == "__main__":
    main()
