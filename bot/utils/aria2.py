import re

import aria2p

from bot.config import ARIA2C_HOST, ARIA2C_PORT, ARIA2C_SECRET
from bot.utils.logger import log

URL_REGEX = re.compile(
    r'^(https?://|magnet:\?|torrent:)',
    re.IGNORECASE,
)

VALID_SCHEMES = {"http", "https", "magnet", "torrent"}
_PATH_TRAVERSAL_PATTERN = re.compile(r'(\.\./|\.\.\\)')


def sanitize_url(url: str) -> str:
    url = url.strip()
    url = url.replace(" ", "%20")
    if _PATH_TRAVERSAL_PATTERN.search(url):
        log.warning(f"Path traversal detected in URL: {url[:80]}")
        return ""
    return url


def validate_url(url: str) -> bool:
    url = url.strip()
    match = URL_REGEX.match(url)
    if not match:
        return False
    matched = match.group(1)
    if matched.startswith("https://") or matched.startswith("http://"):
        return True
    if matched.startswith("magnet:"):
        return True
    if matched.startswith("torrent:"):
        return True
    return False


class Aria2Wrapper:
    def __init__(self):
        self.api = None
        self.connect()

    def connect(self):
        try:
            host = ARIA2C_HOST
            if not host.startswith("http"):
                host = f"http://{host}"

            self.api = aria2p.API(
                aria2p.Client(
                    host=host,
                    port=ARIA2C_PORT,
                    secret=ARIA2C_SECRET,
                )
            )
            log.info("Connected to Aria2c RPC.")
        except Exception as e:
            log.warning(
                "Failed to connect to Aria2c "
                "(this is normal during build/test without the aria2 container): "
                f"{e}"
            )

    def add_download(self, url: str, options: dict | None = None) -> object | None:
        if options is None:
            options = {}

        url = sanitize_url(url)
        if not url:
            log.error("Rejected URL after sanitization")
            return None

        if not validate_url(url):
            log.error(f"Invalid URL format: {url[:80]}")
            return None

        try:
            if url.startswith("magnet:"):
                download = self.api.add_magnet(url, options=options)
            elif url.lower().endswith(".torrent"):
                download = self.api.add_torrent(url, options=options)
            else:
                download = self.api.add_uris([url], options=options)

            log.info(f"Added download: {url} -> {download.gid}")
            return download
        except Exception as e:
            log.error(f"Failed to add download: {e}")
            return None

    def get_download(self, gid: str) -> object | None:
        if not self.api:
            return None
        try:
            return self.api.get_download(gid)
        except Exception as e:
            log.warning(f"Download {gid} not found in Aria2 (may have completed): {e}")
            return None


aria2 = Aria2Wrapper()
