"""YouTube Data API v3: resumable Shorts upload (OAuth installed-app flow) and stats.

    python -m pipeline.youtube --auth     # first-run consent in the browser; caches the token
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

from .core import FIXTURES, ROOT, load_env, read_json

SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.readonly"]


class YouTubeError(RuntimeError):
    pass


class YouTube:
    def __init__(self, dry_run: bool = False, log=None):
        load_env()
        self.dry_run = dry_run
        self.log = log
        self.secrets = ROOT / os.environ.get("YOUTUBE_CLIENT_SECRETS", "secrets/youtube_client_secret.json")
        self.token_file = ROOT / os.environ.get("YOUTUBE_TOKEN_FILE", "secrets/youtube_token.json")
        self._svc = None

    def credentials(self, interactive: bool = False):
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        creds = None
        if self.token_file.exists():
            creds = Credentials.from_authorized_user_file(str(self.token_file), SCOPES)
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        if not creds or not creds.valid:
            if not interactive:
                raise YouTubeError("No valid YouTube token. Run: python -m pipeline.youtube --auth")
            if not self.secrets.exists():
                raise YouTubeError(f"OAuth client file not found: {self.secrets} (SETUP.md step 5)")
            from google_auth_oauthlib.flow import InstalledAppFlow
            flow = InstalledAppFlow.from_client_secrets_file(str(self.secrets), SCOPES)
            creds = flow.run_local_server(port=0)
        self.token_file.parent.mkdir(parents=True, exist_ok=True)
        self.token_file.write_text(creds.to_json(), encoding="utf-8")
        return creds

    def service(self):
        if self._svc is None:
            from googleapiclient.discovery import build
            self._svc = build("youtube", "v3", credentials=self.credentials(), cache_discovery=False)
        return self._svc

    def upload_short(self, video: Path, title: str, description: str, tags: list[str],
                     privacy: str = "public", category_id: str = "28", thumbnail: Path | None = None) -> dict:
        if self.dry_run:
            return {"id": "DRYRUN", "url": "https://youtube.com/shorts/DRYRUN"}
        from googleapiclient.http import MediaFileUpload
        if "#shorts" not in (title + description).lower():
            description = description.rstrip() + "\n\n#Shorts"
        body = {"snippet": {"title": title[:100], "description": description[:4900], "tags": tags[:30],
                            "categoryId": category_id},
                "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}}
        media = MediaFileUpload(str(video), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
        req = self.service().videos().insert(part="snippet,status", body=body, media_body=media)
        resp = None
        while resp is None:
            status, resp = req.next_chunk()
            if status and self.log:
                self.log.info("YouTube upload %d%%", int(status.progress() * 100))
        vid = resp["id"]
        if thumbnail:
            try:  # custom thumbnails need a verified channel; Shorts often ignore them anyway
                self.service().thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(thumbnail))).execute()
            except Exception as e:  # noqa: BLE001
                if self.log:
                    self.log.info("thumbnail not set (%s)", str(e)[:120])
        return {"id": vid, "url": f"https://youtube.com/shorts/{vid}", "privacy": resp.get("status", {}).get("privacyStatus")}

    def stats(self, video_id: str) -> dict:
        if self.dry_run:
            return read_json(FIXTURES / "youtube" / "stats.json")
        items = self.service().videos().list(part="statistics", id=video_id).execute().get("items", [])
        if not items:
            raise YouTubeError(f"video {video_id} not found")
        s = items[0]["statistics"]
        return {"views": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)),
                "comments": int(s.get("commentCount", 0)),
                "_unavailable": ["shares", "saved", "follows"]}  # need YouTube Analytics API


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--auth", action="store_true")
    a = ap.parse_args()
    if a.auth:
        YouTube().credentials(interactive=True)
        print("YouTube token saved.")


if __name__ == "__main__":
    main()
