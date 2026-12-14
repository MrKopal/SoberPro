"""Anonymous read-only Roblox HTTP client. No cookies, redirects or user-provided hosts."""

import http.client
import json
import random
import re
import threading
import time
from collections import OrderedDict, deque
from concurrent.futures import Future
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID, uuid4

from . import __version__


class ApiError(Exception):
    pass


def number(value):
    if not re.fullmatch(r"[1-9][0-9]{0,17}", str(value)):
        raise ValueError("Niepoprawny identyfikator Roblox.")
    return int(value)


def job_id(value):
    if (
        not isinstance(value, str)
        or not re.fullmatch(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}", value, re.IGNORECASE)
        or not UUID(value).int
    ):
        raise ValueError("Nieprawidłowy identyfikator serwera.")
    return value.lower()


def join_url(place, job=None):
    url = f"roblox://experiences/start?placeId={number(place)}"
    if job is not None:
        url += "&gameInstanceId=" + job_id(job)
    return url


def lookup(text):
    """Return kind, query. An explicit prefix disambiguates overlapping ID namespaces."""
    text = text.strip()
    if not text or len(text) > 512:
        raise ValueError("Podaj nazwę, ID lub adres gry.")
    if any(ord(c) < 32 for c in text) or re.search(
        r"(?i)(?:roblox-player:|\.ROBLOSECURITY|gameinfo:|authenticationticket)", text
    ):
        raise ValueError("Użyj publicznej nazwy lub adresu gry.")
    if text.isdecimal():
        return "auto", number(text)
    for kind in ("place", "universe"):
        if text.lower().startswith(kind + ":"):
            return kind, number(text.split(":", 1)[1].strip())
    if "://" in text or "roblox.com/" in text.lower():
        url = urlsplit(text if "://" in text else "https://" + text)
        if url.scheme == "https" and url.netloc.lower() in (
            "www.roblox.com",
            "roblox.com",
            "m.roblox.com",
        ):
            match = re.match(
                r"^/(?:[a-z]{2}(?:-[a-z]{2})?/)?games/(\d+)(?:/|$)", url.path, re.IGNORECASE
            )
            if match:
                return "place", number(match[1])
            if url.path == "/games/start":
                return "place", number(parse_qs(url.query).get("placeId", [""])[0])
        raise ValueError("Wklej publiczny adres https://www.roblox.com/games/…")
    if len(text) > 100 or text.lower().startswith(("roblox:", "roblox-player:")):
        raise ValueError("Wpisz krótszą nazwę lub publiczny adres strony gry.")
    return "search", text


@dataclass(frozen=True)
class Game:
    place: int
    universe: int | None
    title: str
    description: str = ""
    playing: int | None = None
    visits: int | None = None
    capacity: int | None = None
    image: str = ""


@dataclass(frozen=True)
class Server:
    job: str
    playing: int
    capacity: int


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def download(url, body=None):
    request = Request(url, data=body, headers={"User-Agent": f"SoberPro/{__version__} (Linux)"})
    if body is not None:
        request.add_header("Content-Type", "application/json")
    with build_opener(NoRedirect).open(request, timeout=6) as response:
        body = response.read(2_000_001)
        if len(body) > 2_000_000:
            raise ApiError("Zbyt duża odpowiedź serwera.")
        return body


def artwork_url(url):
    return (
        isinstance(url, str)
        and len(url) <= 512
        and bool(re.fullmatch(r"https://(?:[a-z0-9-]+\.)?rbxcdn\.com/[a-zA-Z0-9_./-]+", url))
    )


def count(value):
    return value if type(value) is int and 0 <= value < 2**63 else None


class Client:
    def __init__(self, fetch=download, sleep=time.sleep):
        self.cancelled = threading.Event()
        self.fetch = fetch
        self.sleep = self.cancelled.wait if sleep is time.sleep else sleep
        self.cache = OrderedDict()
        self.lock = threading.Lock()
        self.resume = {}

        self.pending = {}
        self.pages = deque()

    def request(self, url, ttl=90, binary=False, key=None, *, fresh=False, stop=None,
                body=None, preflight=False):
        if body is not None and url not in (
            "https://users.roblox.com/v1/users",
            "https://users.roblox.com/v1/usernames/users",
            "https://presence.roblox.com/v1/presence/users",
        ):
            raise ApiError("Nieobsługiwany adres API.")
        key = key or ((url, body) if body is not None else url)
        if self.cancelled.is_set() or (stop and stop.is_set()):
            raise ApiError("Anulowano.")
        with self.lock:
            expiry, value = self.cache.get(key, (0, None))
            now = time.monotonic()
            if not fresh and expiry > now:
                return value
            future = self.pending.get(key)
            if future is None:
                # The displayed page may have spent our last local read. Reuse
                # only this exact query within its TTL, never during HTTP 429.
                if (preflight and expiry > now and self.page_delay(now) > 0
                        and self.resume.get("games.roblox.com", 0) <= now):
                    return value
                self.pending[key] = owner = Future()
        if future is not None:
            return future.result()
        try:
            result = self._request(url, ttl, binary, key, stop, body)
            owner.set_result(result)
            return result
        except Exception as exc:
            owner.set_exception(exc)
            raise
        finally:
            with self.lock:
                del self.pending[key]

    def _request(self, url, ttl, binary, key, stop, body):
        host = urlsplit(url).hostname
        for attempt in range(3):
            if self.cancelled.is_set() or (stop and stop.is_set()):
                raise ApiError("Anulowano.")
            with self.lock:
                now = time.monotonic()
                if self.resume.get(host, 0) > now:
                    raise ApiError(f"Limit zapytań Roblox. Odczekaj {int(self.resume[host]-now)+1} s.")
                if host == "games.roblox.com" and "/servers/" in urlsplit(url).path:
                    if delay := self.page_delay(now):
                        wait = int(delay) + 1
                        raise ApiError(f"Limit list serwerów. Odczekaj {wait} s.")
                    self.pages.append(now)
            try:
                raw = self.fetch(url) if body is None else self.fetch(url, body)
                value = raw if binary else json.loads(raw)
                if not binary and not isinstance(value, dict):
                    raise ValueError
            except HTTPError as exc:
                exc.close()
                if exc.code == 429:
                    delay = (exc.headers or {}).get("Retry-After", "")
                    try:
                        seconds = (
                            int(delay)
                            if delay.isdigit() and len(delay) <= 8
                            else parsedate_to_datetime(delay).timestamp() - time.time()
                        )
                    except (ValueError, TypeError, OverflowError, OSError):
                        seconds = 60
                    reset = (exc.headers or {}).get("x-ratelimit-reset", "")
                    if reset.isdigit() and len(reset) <= 8:
                        seconds = max(seconds, int(reset))
                    with self.lock:
                        self.resume[host] = max(self.resume.get(host, 0),
                                                time.monotonic() + max(seconds, 1))
                    raise ApiError(f"Limit zapytań Roblox. Odczekaj {int(max(seconds, 1)) + 1} s.") from None
                if exc.code == 404:
                    return {}
                if exc.code < 500:
                    raise ApiError(f"Roblox odrzucił zapytanie (HTTP {exc.code}).") from None
            except (OSError, URLError, http.client.HTTPException):
                pass
            except (ValueError, RecursionError):
                raise ApiError("Nieprawidłowa odpowiedź Roblox.") from None
            else:
                if ttl:
                    with self.lock:
                        self.cache[key] = (time.monotonic() + ttl, value)
                        while len(self.cache) > 64:
                            self.cache.popitem(last=False)
                return value
            if attempt < 2:
                (stop.wait if stop else self.sleep)(0.5 * 2**attempt + random.uniform(0, 0.2))
        raise ApiError("Brak połączenia z Roblox. Sprawdź sieć i spróbuj ponownie.")

    def public_post(self, url, payload, ttl=0, *, stop=None):
        body = json.dumps(payload).encode()
        return self.request(url, ttl, body=body, fresh=not ttl, stop=stop)

    def image(self, url):
        if not artwork_url(url):
            raise ApiError("Nieprawidłowy adres grafiki.")
        raw = self.request(url, 900, binary=True)
        return raw if isinstance(raw, bytes) and raw.startswith(b"\x89PNG\r\n\x1a\n") else b""

    def discover(self, text, *, stop=None):
        kind, query = lookup(text)
        place = None
        if kind == "search":
            result = self.request(
                "https://apis.roblox.com/search-api/omni-search?"
                + urlencode({"searchQuery": query, "sessionId": uuid4()}),
                key=("search", query), stop=stop,
            )
            if not isinstance(result.get("searchResults"), list):
                raise ApiError("Wyszukiwanie niedostępne. Podaj adres gry lub ID.")
            ids = []
            for group in result["searchResults"]:
                if isinstance(group, dict) and group.get("contentGroupType") == "Game":
                    for entry in group.get("contents") or []:
                        try:
                            uid = number(entry["universeId"])
                        except (TypeError, KeyError, ValueError):
                            continue
                        if uid not in ids:
                            ids.append(uid)
            ids = ids[:12]
        elif kind == "universe":
            ids = [query]
        else:
            result = self.request(f"https://apis.roblox.com/universes/v1/places/{query}/universe", stop=stop)
            if result.get("universeId"):
                ids, place = [number(result["universeId"])], query
            else:
                ids = [query] if kind == "auto" else []
        if not ids:
            return []
        joined = ",".join(map(str, ids))
        games = self.request("https://games.roblox.com/v1/games?universeIds=" + joined, stop=stop)
        found = {}
        for item in games.get("data") or []:
            try:
                uid = number(item["id"])
                title = item["name"]
                if uid in ids and isinstance(title, str) and title.strip():
                    found[uid] = Game(
                        place or number(item["rootPlaceId"]),
                        uid,
                        title[:150],
                        str(item.get("description") or "")[:4000],
                        count(item.get("playing")),
                        count(item.get("visits")),
                        count(item.get("maxPlayers")),
                    )
            except (ValueError, KeyError, TypeError):
                continue
        return [found[i] for i in ids if i in found]

    def icons(self, games):
        ids = ",".join(str(number(g.universe)) for g in games)
        result = self.request(
            "https://thumbnails.roblox.com/v1/games/icons?universeIds="
            + ids
            + "&size=150x150&format=Png&isCircular=false",
            600,
        )
        return {
            item["targetId"]: item["imageUrl"]
            for item in result.get("data") or []
            if isinstance(item, dict)
            and count(item.get("targetId"))
            and item.get("state") == "Completed"
            and artwork_url(item.get("imageUrl"))
        }

    def page_delay(self, now):
        """Call under the client lock, including when reserving a request."""
        while self.pages and now - self.pages[0] >= 60:
            self.pages.popleft()
        return max(0, self.pages[0] + 60 - now) if len(self.pages) >= 3 else 0

    def server_wait(self):
        """Seconds until both the local server budget and Roblox allow another read."""
        with self.lock:
            now = time.monotonic()
            return max(self.page_delay(now), self.resume.get("games.roblox.com", 0) - now)

    def servers(self, place, descending=False, cursor="", *, hide_full=True, fresh=False,
                stop=None, preflight=False):
        params = {
            "sortOrder": "Desc" if descending else "Asc",
            "limit": 100,
            "excludeFullGames": "true" if hide_full else "false",
        }
        if cursor:
            params["cursor"] = cursor
        result = self.request(
            f"https://games.roblox.com/v1/games/{number(place)}/servers/Public?"
            + urlencode(params),
            ttl=10, fresh=fresh, stop=stop, preflight=preflight,
        )
        if not isinstance(result.get("data"), list):
            raise ApiError("Nie udało się odczytać listy serwerów.")
        rows = []
        for item in result["data"]:
            try:
                playing, capacity = count(item["playing"]), count(item["maxPlayers"])
                if playing is not None and capacity and playing <= capacity <= 100000:
                    rows.append(Server(job_id(item["id"]), playing, capacity))
            except (ValueError, KeyError, TypeError):
                continue
        token = result.get("nextPageCursor")
        if token is not None and (not isinstance(token, str) or len(token) > 4096):
            raise ApiError("Nieprawidłowy kursor następnej strony.")
        return rows, token or ""
