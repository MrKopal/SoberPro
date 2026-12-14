"""Sober and suite settings. No privileged operations."""

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QLineEdit, QMessageBox

from .ui import Choice, Switch, button, label, row
from .widgets import Page, action, card, note


class SoberPage(Page):
    def __init__(self, suite):
        super().__init__(suite, "Sober")
        self.control = suite.control
        self.status = label("", "section")
        box = card(self.content)
        box.addWidget(self.status)
        row(
            box,
            action("Uruchom Sober", suite.launch),
            button("Ustawienia Sobera", self.configure),
            None,
            button("Sprawdź", suite.poll),
        )
        self.diagnostic = note("")
        box.addWidget(self.diagnostic)
        row(
            box,
            button("Katalog konfiguracji", lambda: self.open(self.control.file.parent)),
            button("Logi", lambda: self.open(self.control.logs)),
            button("Diagnostyka X11", suite.window.advanced.open),
        )
        options = card(self.content)
        options.addWidget(label("Konfiguracja Sobera", "title"))
        self.options = note("")
        options.addWidget(self.options)
        backups = card(self.content)
        row(
            backups, label("Kopie konfiguracji", "title"), None, button("Utwórz kopię", self.backup)
        )
        self.files = Choice()
        self.files.setAccessibleName("Wybierz kopię konfiguracji")
        self.revert = button("Przywróć…", self.restore)
        row(backups, self.files, self.revert)
        backups.addWidget(
            note("Zamknij Sober przed przywróceniem. Najpierw zapiszemy kopię bieżącego pliku.")
        )

    def configure(self):
        self.s.launcher.start(config=True)

    def open(self, path):
        if not path.is_dir() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            self.s.notify("Nie można otworzyć katalogu. Sprawdź instalację i uruchom Sober.")

    def update_status(self):
        self.status.setText(self.s.state)
        self.diagnostic.setText(self.s.window.diagnostic.text())

    def refresh(self):
        self.update_status()
        self.files.clear()
        try:
            for path in sorted(self.control.backups.glob("sober-*.json"), reverse=True):
                if path.is_file() and not path.is_symlink():
                    self.files.addItem(path.stem, path)
            values = self.control.inspect()
            self.options.setText(
                "\n".join(f"{key}    {'tak' if value else 'nie'}" for key, value in values.items())
                or "Brak znanych opcji."
            )
        except (ValueError, RecursionError, OSError):
            self.options.setText("Nie można odczytać config.json. Sprawdź katalog konfiguracji.")
        self.revert.setEnabled(bool(self.files.count()))

    def backup(self):
        try:
            self.control.backup()
            self.s.notify("Zapisano kopię konfiguracji.")
            self.refresh()
        except OSError:
            self.s.notify("Nie można zapisać kopii. Sprawdź plik config.json i wolne miejsce.")

    def restore(self):
        path = self.files.currentData()
        if (
            path
            and QMessageBox.question(
                self, "Przywracanie", f"Zastąpić bieżący config.json plikiem {path.name}?"
            )
            == QMessageBox.StandardButton.Yes
        ):
            self.revert.setEnabled(False)
            self.s.local.submit(lambda: self.control.restore(path), self.restored)

    def restored(self, result, error):
        self.s.notify(
            "Nie przywrócono kopii. Zamknij Sober i sprawdź pliki."
            if error
            else "Przywrócono konfigurację i zapisano kopię poprzedniej wersji."
        )
        self.refresh()


class Preferences(Page):
    def __init__(self, suite):
        super().__init__(suite, "Ustawienia")
        self.settings = suite.window.settings
        box = card(self.content)
        row(
            box,
            label("Wygląd i celownik", "title"),
            None,
            button("Motyw, skróty i przesunięcia", suite.window.advanced.open),
        )
        self.source = note("")
        box.addWidget(self.source)
        self.option(box, "tracking", "Zapisuj sesje i odwiedzone serwery na tym urządzeniu")
        box.addWidget(
            note(
                "Wyłączenie zapisu zachowa historię. Bieżąca gra pozostanie widoczna w podglądzie."
            )
        )
        self.option(
            box, "resolve_titles", "Pobieraj brakujące nazwy i ikony gier automatycznie z Roblox"
        )
        box.addWidget(note("Wysyła ID miejsca i doświadczenia do Roblox w trakcie gry."))
        hotkey = card(self.content)
        hotkey.addWidget(label("Quick Overlay","title"))
        self.quick_key = QLineEdit(self.settings.quick_shortcut)
        self.quick_key.setAccessibleName("Skrót Quick Overlay")
        self.quick_key.setMaxLength(40)
        self.quick_key.setPlaceholderText("Np. F9 lub Ctrl+F9")
        self.quick_apply = button("Zastosuj",None)
        self.quick_status = note("")
        row(hotkey,self.quick_key,self.quick_apply,button("Podgląd",lambda: suite.quick.preview() if suite.quick else None))
        hotkey.addWidget(self.quick_status)
        hotkey.addWidget(note("Esc zamyka panel. Jeśli kompozytor przechwytuje klawisz, przypisz polecenie ~/.local/bin/soberpro quick i wyczyść to pole."))
        switching = card(self.content)
        switching.addWidget(label("Zmiana serwera", "title"))
        self.auto = self.option(
            switching, "auto_switch", "Przełączaj serwery bez każdorazowego pytania"
        )
        switching.addWidget(
            note(
                "Tylko wybór serwera w SoberPro. Zamyka bieżącą grę i uruchamia Sober ponownie. Linki zewnętrzne zawsze wymagają zgody na restart."
            )
        )
        discord = card(self.content)
        discord.addWidget(label("Discord Rich Presence", "title"))
        discord.addWidget(
            note(
                "Podaj publiczny Application ID własnej aplikacji Discord. "
                "Gdy udostępnianie działa, Discord zobaczy aktywność Roblox. "
                "Sober ma też niezależne ustawienie Discord RPC."
            )
        )
        self.client = QLineEdit(self.settings.client_id)
        self.client.setMaxLength(21)
        self.client.setAccessibleName("Discord Application ID")
        self.client.setPlaceholderText("Application ID")
        self.client.editingFinished.connect(self.save_client)
        row(discord, self.client, button("Zastosuj", self.save_client))
        self.option(discord, "discord", "Udostępniaj aktywność przez lokalny Discord")
        self.title = self.option(discord, "share_title", "Pokaż tytuł gry")
        self.art = self.option(
            discord, "share_art", "Pokaż grafikę gry przy tytule, gdy jest dostępna"
        )
        self.option(discord, "share_time", "Pokaż czas trwania sesji")
        self.feedback = note("")
        discord.addWidget(self.feedback)
        suite.rpc.status.connect(self.feedback.setText)
        self.refresh()

    def option(self, layout, key, title):
        switch = Switch(self.s.window.theme, title)
        switch.setChecked(getattr(self.settings, key))
        row(layout, note(title, ""), switch)
        switch.clicked.connect(lambda value: self.apply(key, value))
        return switch

    def save_client(self):
        self.apply("client_id", self.client.text().strip())

    def apply(self, key, value):
        if key == "auto_switch":
            if (
                value
                and QMessageBox.question(
                    self,
                    "Automatyczna zmiana serwera",
                    "Zezwolić SoberPro na zamykanie bieżącej gry po każdym wyborze serwera w aplikacji? "
                    "Niezapisany postęp może zostać utracony. Nie wymusimy zamknięcia.",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                != QMessageBox.StandardButton.Yes
            ):
                self.auto.setChecked(False)
                return
            self.s.launcher.automatic = value
        setattr(self.settings, key, value)
        self.s.window.changed.emit()
        self.s.update_tracking()
        if key == "resolve_titles" and value:
            self.s.resolve_current()
        self.s.presence()
        self.refresh()

    def refresh(self):
        self.source.setText(self.s.window.source.text())
        self.art.setEnabled(self.settings.share_title)
