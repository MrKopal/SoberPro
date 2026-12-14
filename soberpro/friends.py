"""User-selected contacts. Never access a browser, a Sober identity or a session cookie."""

from dataclasses import dataclass, replace
import re
import threading
import time

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QCheckBox, QLabel, QLineEdit, QVBoxLayout, QWidget

from .discovery import thumbnail
from .roblox import ApiError, Game, artwork_url, job_id, number
from .ui import button, row
from .widgets import card, clear, favourite_button, note


@dataclass(frozen=True)
class Friend:
    uid: int
    name: str
    display: str
    avatar: str = ""
    status: int | None = None
    game: str = ""
    place: int | None = None
    job: str | None = None

    @property
    def target(self):
        return bool(self.status == 2 and self.place and self.job)

    @property
    def rank(self):
        if self.target:
            return 0
        return {2: 1, 1: 2, 3: 2, 0: 3}.get(self.status, 4)

    @property
    def description(self):
        return {2: self.game or "W grze", 1: "Online", 3: "W Studio", 0: "Offline"}.get(
            self.status, "Status niedostępny"
        )


def filtered_friends(
    profiles, query="", online=False, joinable=False, favourites=(), recent=(), mode=0
):
    query = query.lstrip("@").casefold().strip()
    rows = (
        p
        for p in profiles
        if query in (p.name + " " + p.display).casefold()
        and (not online or p.rank < 3)
        and (not joinable or p.target)
        and (mode != 1 or p.uid in favourites)
        and (mode != 2 or p.uid in recent)
    )
    return sorted(
        rows,
        key=lambda p: (
            p.rank,
            recent.index(p.uid) if mode == 2 else p.uid not in favourites,
            p.display.casefold(),
        ),
    )


class PresenceService:
    def __init__(self, api):
        self.api = api

    def read(self, ids, *, stop=None):
        data = self.api.public_post(
            "https://presence.roblox.com/v1/presence/users", {"userIds": ids}, stop=stop
        )
        return {
            p["userId"]: p
            for p in data.get("userPresences", [])
            if isinstance(p, dict) and p.get("userId") in ids
        }

    def apply(self, profile, data):
        status = data.get("userPresenceType")
        if type(status) is not int or status not in (0, 1, 2, 3):
            return profile
        place = job = None
        if (
            status == 2 and not data.get("isPrivate")
            and all(data.get(key, True) is True for key in ("canJoin", "isJoinable"))
        ):
            try:
                place, job = number(data["placeId"]), job_id(data["gameId"])
            except (KeyError, ValueError):
                pass
        title = data.get("lastLocation")
        return replace(
            profile,
            status=status,
            place=place,
            job=job,
            game=title[:100] if status == 2 and isinstance(title, str) else "",
        )


class FriendsService:
    def __init__(self, api):
        self.api, self.presence = api, PresenceService(api)

    def lookup(self, text, *, stop=None):
        name = text.strip().lstrip("@")
        if name.isdecimal():
            return number(name)
        if not re.fullmatch(r"[a-zA-Z0-9_]{2,20}", name):
            raise ApiError("Wpisz publiczny login Roblox lub ID.")
        data = self.api.public_post(
            "https://users.roblox.com/v1/usernames/users",
            {"usernames": [name], "excludeBannedUsers": True},
            90, stop=stop,
        )
        for profile in data.get("data", []):
            if str(profile.get("name", "")).casefold() == name.casefold():
                return number(profile["id"])
        raise ApiError("Nie znaleziono takiego loginu.")

    def public_ids(self, account, *, stop=None):
        uid = self.lookup(account, stop=stop)
        data = self.api.request(
            f"https://friends.roblox.com/v1/users/{uid}/friends", 60, stop=stop
        )
        if not isinstance(data.get("data"), list):
            raise ApiError("Roblox nie udostępnił listy znajomych.")
        ids = dict.fromkeys(
            row["id"] for row in data["data"] if isinstance(row, dict)
            and type(row.get("id")) is int and 0 < row["id"] < 10**18
        )
        if not ids:
            raise ApiError("Brak widocznych znajomych.")
        return list(ids)

    def profiles(self, ids, fresh=False, *, stop=None):
        ids = list(dict.fromkeys(number(i) for i in ids))[:50]
        if not ids:
            return [], ""
        data = self.api.public_post(
            "https://users.roblox.com/v1/users",
            {"userIds": ids, "excludeBannedUsers": True},
            0 if fresh else 120, stop=stop,
        )
        profiles = [
            Friend(u["id"], u["name"][:40], u["displayName"][:50])
            for u in data.get("data", [])
            if isinstance(u, dict)
            and u.get("id") in ids
            and isinstance(u.get("name"), str)
            and isinstance(u.get("displayName"), str)
        ]
        if not profiles:
            raise ApiError("Nie znaleziono dostępnych profili.")
        warnings = []
        if len(profiles) != len(ids):
            warnings.append("Niektóre profile są niedostępne.")
        try:
            states = self.presence.read(ids, stop=stop)
            profiles = [self.presence.apply(p, states.get(p.uid, {})) for p in profiles]
        except ApiError as exc:
            warnings.append("Status niedostępny. " + str(exc))
        try:
            data = self.api.request(
                "https://thumbnails.roblox.com/v1/users/avatar-headshot?userIds="
                + ",".join(map(str, ids))
                + "&size=150x150&format=Png&isCircular=false",
                300, stop=stop,
            )
            urls = {
                u["targetId"]: u["imageUrl"]
                for u in data.get("data", [])
                if isinstance(u, dict)
                and u.get("targetId") in ids
                and u.get("state") == "Completed"
                and artwork_url(u.get("imageUrl"))
            }
            profiles = [replace(p, avatar=urls.get(p.uid, "")) for p in profiles]
        except ApiError:
            warnings.append("Brak awatarów.")
        return profiles, " ".join(warnings)

    def check(self, friend, discovery, stop):
        if not friend.target:
            raise ApiError("Roblox nie udostępnia dokładnego celu.")
        discovery.public_target(friend.place, friend.job, stop)
        if stop.is_set():
            raise ApiError("Anulowano.")
        current = self.presence.apply(
            Friend(friend.uid, friend.name, friend.display),
            self.presence.read([friend.uid], stop=stop).get(friend.uid, {}),
        )
        if not current.target or (current.place, current.job) != (friend.place, friend.job):
            raise ApiError("Znajomy zmienił serwer lub ukrył status. Odśwież listę.")
        return Game(current.place, None, current.game or f"Place {current.place}"), current.job


class Contacts(QWidget):
    def __init__(self, suite):
        super().__init__()
        from .ui import Choice

        self.s = suite
        self.service = FriendsService(suite.api)
        self.stop = threading.Event()
        self.version = self.last = self.page = 0
        self.profiles = []
        self.pending = None
        self.busy = False
        self.data = suite.store.options("contacts") or {}
        for key in ("ids", "stars", "recent"):
            seq = self.data.get(key)
            self.data[key] = (
                [i for i in seq if type(i) is int and 0 < i < 10**18][:50]
                if isinstance(seq, list)
                else []
            )
        layout = QVBoxLayout(self)
        layout.addWidget(
            note(
                "Wpisz własny login lub ID i pobierz publiczną listę. Jeśli Roblox odmówi, dodaj kontakt ręcznie. Bez logowania."
            )
        )
        self.field = QLineEdit()
        self.field.setMaxLength(40)
        self.field.setPlaceholderText("Szukaj lub dodaj @login / ID")
        self.field.textChanged.connect(self.reset)
        self.add = button("Dodaj", self.insert)
        self.refresh = button("Odśwież", self.reload)
        row(layout, self.field, self.add, self.refresh)
        self.public = button("Pobierz znajomych", lambda: self.reload(account=self.field.text().strip()))
        self.more = button("Pobierz kolejnych", lambda: self.reload(continuing=True))
        self.remaining = []
        self.account = None
        self.more.hide()
        self.refresh.setText("Kontakty lokalne")
        row(layout, self.public, self.more, None)
        self.mode = Choice()
        self.mode.addItems(["Wszyscy", "Ulubieni", "Ostatnio razem"])
        self.mode.currentIndexChanged.connect(self.reset)
        self.online = QCheckBox("Online")
        self.joinable = QCheckBox("Można dołączyć")
        self.joinable.setToolTip(
            "Roblox podał miejsce i serwer. Dostępność sprawdzamy przed dołączeniem."
        )
        for control in (self.online, self.joinable):
            control.toggled.connect(self.reset)
        row(layout, self.mode, self.online, self.joinable, None)
        self.info = note("")
        layout.addWidget(self.info)
        self.list = QVBoxLayout()
        layout.addLayout(self.list)
        self.back = button("Wstecz", lambda: self.turn(-1))
        self.next = button("Dalej", lambda: self.turn(1))
        row(layout, None, self.back, self.next)
        layout.addStretch()
        suite.launcher.finished.connect(self.finished)
        self.render()

    def save(self):
        self.s.store.configure("contacts", self.data)

    def reset(self, *_):
        self.page = 0
        self.render()

    def turn(self, delta):
        self.page = max(0, self.page + delta)
        self.render()

    def load(self):
        if not self.busy and time.monotonic() - self.last > 45:
            self.reload(account=self.account)

    def insert(self):
        if not self.field.text().strip() or len(self.data["ids"]) >= 50:
            self.info.setText("Podaj login lub ID. Lista mieści 50 kontaktów.")
            return
        self.reload(self.field.text())

    def cancel(self):
        self.version += 1
        self.stop.set()
        self.loading(False)

    def loading(self, busy):
        self.busy = busy
        self.add.setEnabled(not busy)
        self.refresh.setEnabled(not busy)
        self.public.setEnabled(not busy)
        self.more.setEnabled(not busy)

    def reload(self, name="", *, account=None, continuing=False):
        if account == "":
            self.info.setText("Podaj login lub ID właściciela listy.")
            return
        if self.busy:
            return
        self.cancel()
        version = self.version
        self.stop = stop = threading.Event()
        ids = list(self.remaining if continuing else self.data["ids"])
        public = continuing or account is not None
        self.info.setText("Pobieranie profili…")
        self.loading(True)

        def work():
            if account is not None:
                ids[:] = self.service.public_ids(account, stop=stop)
            uid = self.service.lookup(name, stop=stop) if name else None
            if uid and uid not in ids:
                ids.append(uid)
            profiles, warning = self.service.profiles(ids, True, stop=stop)
            if uid and not any(p.uid == uid for p in profiles):
                raise ApiError("Nie można dodać profilu.")
            return profiles, warning

        def done(result, error):
            if self.version != version:
                return
            self.loading(False)
            if result:
                profiles, warning = result
                self.profiles = self.profiles + profiles if continuing else profiles
                if not continuing:
                    self.account = account
                self.remaining = ids[50:] if public else []
                self.more.setVisible(bool(self.remaining))
                self.last = time.monotonic()
                if not public:
                    self.data["ids"] = ids
                    self.save()
                if name or account:
                    self.field.clear()
                source = f"Publiczna lista · pozostało {len(self.remaining)}" if public else "Kontakty lokalne"
                self.info.setText(source + " · " + (warning or "Przed dołączeniem sprawdzimy serwer."))
            else:
                if not name and not continuing:
                    self.profiles = []
                    self.remaining = []
                    self.more.hide()
                self.last = 0
                self.info.setText(error)
            self.reset()

        self.s.work.submit(work, done)

    def favourite(self, uid):
        stars = self.data["stars"]
        stars.remove(uid) if uid in stars else stars.append(uid)
        self.save()
        self.render()

    def remove(self, uid):
        self.cancel()
        for seq in self.data.values():
            if isinstance(seq, list) and uid in seq:
                seq.remove(uid)
        self.profiles = [p for p in self.profiles if p.uid != uid]
        self.save()
        self.reset()

    def join(self, profile):
        if self.busy or self.s.launcher.busy:
            return
        self.stop = stop = threading.Event()
        self.loading(True)
        self.info.setText("Sprawdzam dostępność i bieżący serwer znajomego…")
        generation = self.s.launcher.generation
        visit = self.s.visit

        def done(result, error):
            if stop.is_set():
                return
            self.loading(False)
            self.info.setText(error or "")
            if result and visit != self.s.visit:
                self.info.setText("Sesja zmieniła się. Wybierz znajomego ponownie.")
                return
            if result and self.s.launcher.generation == generation and not self.s.launcher.busy:
                self.pending = profile
                self.s.play(*result)

        self.s.work.submit(lambda: self.service.check(profile, self.s.discovery, stop), done)

    def finished(self, success):
        target, self.pending = self.pending, None
        if (
            success
            and target
            and self.s.window.settings.tracking
            and self.s.visit
            and (self.s.visit.place, self.s.visit.job) == (target.place, target.job)
        ):
            self.data["recent"] = (
                [target.uid] + [i for i in self.data["recent"] if i != target.uid]
            )[:15]
            self.save()

    def render(self):
        self.version_art = getattr(self, "version_art", 0) + 1
        version = self.version_art
        clear(self.list)
        rows = filtered_friends(
            self.profiles,
            self.field.text(),
            self.online.isChecked(),
            self.joinable.isChecked(),
            self.data["stars"],
            self.data["recent"],
            self.mode.currentIndex(),
        )
        self.back.setEnabled(self.page > 0)
        self.next.setEnabled(len(rows) > 5 * (self.page + 1))
        if not rows:
            self.list.addWidget(note("Brak pasujących kontaktów."))
        for profile in rows[self.page * 5 : self.page * 5 + 5]:
            box = card(self.list)
            pic = QLabel()
            pic.setFixedSize(46, 46)
            pic.setPixmap(self.s.window.windowIcon().pixmap(42, 42))
            if profile.avatar:

                def paint(raw, error, widget=pic):
                    if version == self.version_art and raw:
                        widget.setPixmap(
                            thumbnail(raw).scaled(
                                46,
                                46,
                                Qt.AspectRatioMode.KeepAspectRatio,
                                Qt.TransformationMode.SmoothTransformation,
                            )
                        )

                self.s.work.submit(lambda url=profile.avatar: self.s.api.image(url), paint, 0)
            star = favourite_button(self.s, lambda u=profile.uid: self.favourite(u))
            star.setChecked(profile.uid in self.data["stars"])
            join = button("Dołącz", lambda p=profile: self.join(p))
            join.setEnabled(profile.target)
            row(
                box,
                pic,
                note(profile.display + "  @" + profile.name, "section"),
                star,
                join,
                button("Usuń" if profile.uid in self.data["ids"] else "Ukryj", lambda u=profile.uid: self.remove(u)),
            )
            box.addWidget(
                note(
                    profile.description
                    + ("" if profile.target else " · Brak udostępnionego serwera")
                )
            )
