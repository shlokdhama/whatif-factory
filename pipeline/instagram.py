"""Instagram Graph API: business discovery, Reels publishing (resumable upload), insights.

    python -m pipeline.instagram --refresh-token   # extend the long-lived token, rewrite .env
    python -m pipeline.instagram --check           # verify token + IG user id
"""
from __future__ import annotations

import argparse
import os
import re
import time
from pathlib import Path

import requests

from .core import FIXTURES, ROOT, load_env, read_json

GRAPH = "https://graph.facebook.com/{v}"
RUPLOAD = "https://rupload.facebook.com/ig-api-upload/{v}/{container}"

MEDIA_FIELDS_FULL = "id,caption,media_type,media_product_type,permalink,timestamp,like_count,comments_count,view_count,media_url"
MEDIA_FIELDS_BASIC = "id,caption,media_type,media_product_type,permalink,timestamp,like_count,comments_count,media_url"
INSIGHT_METRICS = ["views", "reach", "likes", "comments", "shares", "saved", "total_interactions",
                   "ig_reels_avg_watch_time", "follows"]


class InstagramError(RuntimeError):
    pass


class Instagram:
    def __init__(self, dry_run: bool = False, log=None):
        load_env()
        self.dry_run = dry_run
        self.log = log
        self.token = os.environ.get("IG_ACCESS_TOKEN")
        self.user_id = os.environ.get("IG_USER_ID")
        self.v = os.environ.get("IG_GRAPH_VERSION", "v23.0")
        self.base = GRAPH.format(v=self.v)

    def _require(self):
        if not (self.token and self.user_id):
            raise InstagramError("IG_ACCESS_TOKEN / IG_USER_ID missing in .env (SETUP.md step 4)")

    def _get(self, path: str, params: dict) -> dict:
        self._require()
        r = requests.get(f"{self.base}/{path}", params={**params, "access_token": self.token}, timeout=60)
        body = r.json()
        if "error" in body:
            raise InstagramError(body["error"].get("message", str(body["error"])))
        return body

    def _post(self, path: str, data: dict) -> dict:
        self._require()
        r = requests.post(f"{self.base}/{path}", data={**data, "access_token": self.token}, timeout=120)
        body = r.json()
        if "error" in body:
            raise InstagramError(body["error"].get("message", str(body["error"])))
        return body

    # ---------- research ----------
    def business_discovery(self, username: str, limit: int = 30) -> dict:
        """Last `limit` media of another professional account. Falls back to fields without
        view_count if the API rejects it (it is not exposed for every account/media type)."""
        if self.dry_run:
            path = FIXTURES / "instagram" / f"discovery_{username}.json"
            return read_json(path if path.exists() else FIXTURES / "instagram" / "discovery_default.json")
        for fields in (MEDIA_FIELDS_FULL, MEDIA_FIELDS_BASIC):
            q = f"business_discovery.username({username}){{username,followers_count,media_count,media.limit({limit}){{{fields}}}}}"
            try:
                body = self._get(self.user_id, {"fields": q})
                bd = body["business_discovery"]
                bd["_fields"] = "full" if fields is MEDIA_FIELDS_FULL else "basic"
                return bd
            except InstagramError as e:
                if fields is MEDIA_FIELDS_BASIC or "view_count" not in str(e) and "field" not in str(e).lower():
                    raise
                if self.log:
                    self.log.warning("business_discovery(%s) rejected view_count (%s); retrying without it", username, e)
        raise InstagramError("unreachable")

    # ---------- publishing ----------
    def publish_reel(self, video: Path, caption: str, thumb_offset_ms: int = 0,
                     poll_s: int = 10, max_wait_s: int = 900) -> dict:
        if self.dry_run:
            return {"id": "dry_ig_media", "permalink": "https://www.instagram.com/reel/DRYRUN/"}
        video = Path(video)
        container = self._post(f"{self.user_id}/media", {
            "media_type": "REELS", "upload_type": "resumable", "caption": caption,
            "share_to_feed": "true", "thumb_offset": str(int(thumb_offset_ms))})["id"]
        size = video.stat().st_size
        with open(video, "rb") as f:
            r = requests.post(RUPLOAD.format(v=self.v, container=container),
                              headers={"Authorization": f"OAuth {self.token}", "offset": "0",
                                       "file_size": str(size)}, data=f, timeout=900)
        if r.status_code >= 300 or not r.json().get("success", True):
            raise InstagramError(f"rupload failed {r.status_code}: {r.text[:300]}")
        waited = 0
        while waited < max_wait_s:
            st = self._get(container, {"fields": "status_code,status"})
            code = st.get("status_code")
            if code == "FINISHED":
                break
            if code in ("ERROR", "EXPIRED"):
                raise InstagramError(f"container {code}: {st.get('status')}")
            time.sleep(poll_s)
            waited += poll_s
        else:
            raise InstagramError("timed out waiting for Instagram to process the video")
        media_id = self._post(f"{self.user_id}/media_publish", {"creation_id": container})["id"]
        info = self._get(media_id, {"fields": "permalink"})
        return {"id": media_id, "permalink": info.get("permalink")}

    # ---------- analytics ----------
    def insights(self, media_id: str) -> dict:
        """Returns {metric: value} for every metric the API returns; lists the rest under _unavailable."""
        if self.dry_run:
            return read_json(FIXTURES / "instagram" / "insights.json")
        out, unavailable = {}, []
        remaining = list(INSIGHT_METRICS)
        while remaining:
            try:
                body = self._get(f"{media_id}/insights", {"metric": ",".join(remaining)})
                for item in body.get("data", []):
                    vals = item.get("values") or [{}]
                    out[item["name"]] = vals[0].get("value", item.get("total_value", {}).get("value"))
                break
            except InstagramError as e:
                bad = [m for m in remaining if m in str(e)]
                if not bad:  # can't tell which one; query one by one
                    for m in remaining:
                        try:
                            body = self._get(f"{media_id}/insights", {"metric": m})
                            vals = body["data"][0].get("values") or [{}]
                            out[m] = vals[0].get("value")
                        except (InstagramError, KeyError, IndexError):
                            unavailable.append(m)
                    break
                unavailable += bad
                remaining = [m for m in remaining if m not in bad]
        out["_unavailable"] = unavailable
        return out

    # ---------- token ----------
    def refresh_token(self) -> tuple[str, int | None]:
        app_id, secret = os.environ.get("META_APP_ID"), os.environ.get("META_APP_SECRET")
        if not (app_id and secret and self.token):
            raise InstagramError("META_APP_ID, META_APP_SECRET and IG_ACCESS_TOKEN are required")
        r = requests.get(f"{self.base}/oauth/access_token", params={
            "grant_type": "fb_exchange_token", "client_id": app_id, "client_secret": secret,
            "fb_exchange_token": self.token}, timeout=60).json()
        if "access_token" not in r:
            raise InstagramError(f"refresh failed: {r}")
        return r["access_token"], r.get("expires_in")


def _rewrite_env(key: str, value: str) -> None:
    env = ROOT / ".env"
    text = env.read_text(encoding="utf-8") if env.exists() else ""
    if re.search(rf"^{key}=.*$", text, re.M):
        text = re.sub(rf"^{key}=.*$", f"{key}={value}", text, flags=re.M)
    else:
        text += f"\n{key}={value}\n"
    env.write_text(text, encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh-token", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    ig = Instagram()
    if a.refresh_token:
        tok, exp = ig.refresh_token()
        _rewrite_env("IG_ACCESS_TOKEN", tok)
        print(f"Token refreshed; expires in {int(exp or 0) // 86400} days. .env updated.")
    if a.check:
        print(ig._get(ig.user_id, {"fields": "username,followers_count,media_count"}))


if __name__ == "__main__":
    main()
