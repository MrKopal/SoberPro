"""Sober and suite settings. No privileged operations."""

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QLineEdit, QMessageBox

from . import gpu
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
        graphics = card(self.content)
        self.gpu_mode = Choice()
        self.gpu_mode.setAccessibleName("Tryb wyboru GPU")
        for value, title in gpu.MODES.items():
            self.gpu_mode.addItem(title, value)
        self.gpu_mode.setCurrentIndex(self.gpu_mode.findData(self.settings.gpu_mode))
        self.gpu_device = Choice()
        self.gpu_device.setAccessibleName("Karta graficzna Sobera")
        row(graphics, label("Grafika i wydajność", "title"), None,
            button("Odśwież", self.scan_gpu, "refresh"), button("Przywróć domyślne", self.reset_gpu))
        graphics.addWidget(note("Tryb automatyczny preferuje kartę dedykowaną, a oszczędny zintegrowaną. "
                                "Zmiana wymaga ponownego uruchomienia Sobera. Nie przerywa gry."))
        graphics.addWidget(self.gpu_mode)
        graphics.addWidget(self.gpu_device)
        self.inventory = note("")
        self.next_gpu = note("", "")
        self.gpu_info = note("")
        for widget in (self.inventory, self.next_gpu, self.gpu_info):
            graphics.addWidget(widget)
        self.scan_gpu()
        self.gpu_mode.activated.connect(self.choose_gpu)
        self.gpu_device.activated.connect(self.choose_gpu)
        suite.launcher.dispatched.connect(self.last_launch)
        suite.launcher.finished.connect(self.last_launch)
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

    def last_launch(self):
        launcher = self.s.launcher
        self.gpu_info.setText("Ostatni start: " + launcher.last_gpu)
        self.show_renderer()

    def show_renderer(self):
        monitor = self.s.monitor
        instance = monitor.instance
        pid = self.s.launcher.gpu_pid
        ids = monitor.reader.vulkan_id
        if ids and pid and instance and instance[2].strip() == str(pid):
            # Report only the model that Roblox identified, never infer a PCI
            # address from a model shared by multiple installed cards.
            model = next((f"{c.vendor} {c.model}" for c in self.cards if c.ids == ids), ids)
            self.gpu_info.setText(self.gpu_info.text() + "\nVulkan w logu gry: " + model)
        elif pid:
            self.gpu_info.setText(self.gpu_info.text() + "\nBrak potwierdzenia Vulkan. Odśwież podczas gry.")

    def scan_gpu(self):
        try:
            self.cards = gpu.detect()
        except (OSError, ValueError, RuntimeError):
            self.cards = []
        self.gpu_device.clear()
        self.gpu_device.addItem("Wybierz kartę…", "")
        kinds = {"integrated": "zintegrowana", "dedicated": "dedykowana", "unknown": "typ nieznany"}
        lines = []
        for card in self.cards:
            name = f"{card.vendor} {card.model} · {card.pci}"
            self.gpu_device.addItem(name, card.key)
            lines.append(f"{name} · {kinds[card.kind]} · {card.driver or 'brak sterownika'} · {card.mechanism}")
        self.inventory.setText("\n".join(lines or ["Nie wykryto kart PCI."]) + "\n" + gpu.power())
        self.gpu_device.setCurrentIndex(max(0, self.gpu_device.findData(self.settings.gpu_id)))
        self.preview_gpu()
        self.last_launch()
        launcher = self.s.launcher
        pid, env = launcher.gpu_pid, launcher.gpu_env
        if pid:
            def show(result, error):
                if pid == launcher.gpu_pid:
                    self.gpu_info.setText("Ostatni start: " + launcher.last_gpu + "\n"
                                          + (result or "Użycie GPU niepotwierdzone"))
                    self.show_renderer()
            self.s.local.submit(lambda: gpu.diagnostics(pid, env), show)

    def preview_gpu(self):
        self.gpu_device.setVisible(self.settings.gpu_mode == "manual")
        plan = gpu.preference(self.settings, self.cards)
        self.next_gpu.setText("Następny start: " + plan.status
                              + (" · wymaga testu Flatpak" if plan.env else ""))

    def choose_gpu(self):
        self.settings.gpu_mode = self.gpu_mode.currentData()
        self.settings.gpu_id = self.gpu_device.currentData()
        self.preview_gpu()
        self.s.window.changed.emit()

    def reset_gpu(self):
        self.gpu_mode.setCurrentIndex(self.gpu_mode.findData("auto"))
        self.gpu_device.setCurrentIndex(0)
        self.choose_gpu()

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
