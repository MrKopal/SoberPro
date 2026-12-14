# Praca na laptopie i wydania

Używaj lokalnego Git i GitHub CLI z dostępem do prywatnego MrKopal/SoberPro.
Nie kopiuj poświadczeń z innej maszyny. Zaloguj się lokalnie i sprawdź konto
oraz prywatność. Przerwij publikację przy każdej niezgodności.

```sh
unset GH_TOKEN GITHUB_TOKEN GH_HOST GH_REPO
gh auth status --hostname github.com
gh api --hostname github.com user --jq .login
gh repo view MrKopal/SoberPro --json nameWithOwner,visibility,url
gh auth setup-git --hostname github.com
git clone -b main https://github.com/MrKopal/SoberPro.git
cd SoberPro
git fetch origin --tags
git switch main
git pull --ff-only origin main
python3 -m venv .venv
. .venv/bin/activate
python -m pip install PyQt6==6.11.0 'PyQt6-Qt6>=6.11,<6.12' python-xlib==0.33
python -B -m unittest discover -s tests -v
python -B -m soberpro diagnose
```

Wymagania systemowe i alternatywa z pakietami Void są w README.md.
Sprawdź VERIFICATION.md. Do pracy nad rozszerzeniami przejdź na develop,
przeczytaj DEVELOPMENT_STATUS.md i utwórz własną gałąź.

```sh
git fetch origin
git switch develop
git pull --ff-only origin develop
git switch -c feature/local-fix
git diff --check
git status --short
```

Synchronizuj tylko czyste drzewo. Dodawaj konkretne ścieżki, przejrzyj
`git diff --cached` i historię wychodzącą. Nie wysyłaj kopii, lokalnych
ustawień, logów, baz danych, zasobów Roblox ani danych autoryzacji.
Zbuduj paczkę wyłącznie z przetestowanej gałęzi wydania w pustym katalogu.

```sh
python3 -B build_release.py --output dist
(cd dist && sha256sum -c SHA256SUMS)
shellcheck install.sh packaging/install-archive.sh.in dist/install-soberpro.sh
bats tests/install.bats
```

Przed wysłaniem konkretnej gałęzi sprawdź ponownie konto MrKopal, prywatność,
oba adresy origin i wszystkie osiągalne commity. Nie wymuszaj aktualizacji.
Tag i wydanie wymagają pełnej weryfikacji gry, aktualizacji oraz paczki.
Po publikacji sprawdź odległy commit, tag, rozmiary i sumy pobranych plików.
Aby wrócić do wydania, pobierz je do pustego katalogu i sprawdź sumy.

```sh
gh release download v2.1.1 --repo MrKopal/SoberPro --dir recovery
cd recovery
sha256sum -c SHA256SUMS
sh install-soberpro.sh
```
