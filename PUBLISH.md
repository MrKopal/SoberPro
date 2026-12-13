# Publikacja SoberPro

## Paczka dla Linuksa

W katalogu źródłowym wykonaj polecenia w zwykłej sesji użytkownika.

```sh
python3 -B build_release.py
(cd dist && sha256sum -c SHA256SUMS)
```

Skrypt tworzy archiwum z jawnej listy plików. Przy ponownej kompilacji użyj
`--output inny-katalog`. Prześlij do jednego wydania w GitHub Releases trzy pliki
`SoberPro-2.1.0-Linux.tar`, `install-soberpro.sh` oraz `SHA256SUMS`. Skrypt zawiera
sumę konkretnego archiwum. GitHub automatycznie tworzy też inne archiwa źródłowe,
które mają własne sumy.

## Pierwsze wysłanie na osobne konto GitHub

Wybierz osobny klucz SSH, aby odseparować konta. [Instrukcja GitHub](https://docs.github.com/en/account-and-profile/how-tos/account-management/managing-multiple-accounts?platform=linux)
opisuje pracę z kilkoma kontami. Ustaw nazwę użytkownika i e-mail przypisany do
docelowego konta. Możesz użyć adresu noreply widocznego w ustawieniach GitHub.

```sh
LOGIN='TWOJ_LOGIN'
EMAIL='ADRES_Z_USTAWIEN_GITHUB'
KEY="$HOME/.ssh/id_ed25519_soberpro"
mkdir -p -m 700 "$HOME/.ssh"
test -e "$KEY" || ssh-keygen -t ed25519 -C "$EMAIL" -f "$KEY"
cat "$KEY.pub"
```

Po zalogowaniu się na właściwe konto [dodaj wyłącznie klucz publiczny](https://github.com/settings/ssh/new).
[Utwórz puste repozytorium](https://github.com/new) o nazwie SoberPro bez README,
licencji i pliku .gitignore. Sprawdź konto w odpowiedzi SSH przed wysłaniem.
GitHub przy udanym teście SSH wyświetla powitanie i kończy połączenie z kodem 1.

```sh
ssh -F /dev/null -i "$KEY" -o IdentitiesOnly=yes -T git@github.com
```

W tym samym terminalu, z katalogu czystych źródeł SoberPro, wykonaj poniższe polecenia.
Ustawienia Git dotyczą wyłącznie tego repozytorium.

```sh
git init -b main
git config --local user.name "$LOGIN"
git config --local user.email "$EMAIL"
git config --local core.sshCommand 'ssh -F /dev/null -i ~/.ssh/id_ed25519_soberpro -o IdentitiesOnly=yes'
git remote add origin "git@github.com:$LOGIN/SoberPro.git"
git add .
git diff --cached --stat
git commit -m "SoberPro 2.1.0"
git tag v2.1.0
git push -u origin main
git push origin v2.1.0
```

[GitHub opisuje import lokalnego projektu](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github?platform=linux).
Przed publikacją przejrzyj listę plików oraz zdecyduj o licencji i widoczności projektu.
