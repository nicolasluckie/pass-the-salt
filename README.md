# 🧂 Pass the Salt (pts)

An OpenSSL encryption/decryption wrapper for files and folders using AES-256-CBC with PBKDF2.

## ▶️ Example command

Encrypt a file with AES‑256‑CBC, salt, and PBKDF2 (prompts for password):

```cmd
pts encrypt -i secret.txt --iter 10000
```

## ✨ Features

- Encrypt/decrypt files and folders (folders are archived before encryption)
- AES-256-CBC with `-salt`, `-pbkdf2`, and configurable iterations (default: 10000)
- Password from prompt, `-p`, or env var `PTS_PASSWORD`
- Smart default naming: inserts `.encrypted` before extensions (e.g., `file.encrypted.txt`)
- Auto-extract decrypted archives (`.zip` or `.tar.gz`) unless `--no-extract`
- Optional post-encrypt delete prompt (single-key `y`/`n` on Windows)

## 🔧 Prerequisites

- Python 3.8+
- OpenSSL CLI on PATH (`openssl`)
  - Windows: `choco install openssl` or `winget install ShiningLight.OpenSSL`

## 📦 Files

- `pts.py` — main Python CLI
- `pts.bat` — Windows wrapper to run `pts.py` easily from Explorer or CMD

## 🚀 Quick Start

Clone:
```cmd
git clone https://github.com/nicolasluckie/pass-the-salt
cd pass-the-salt
```

Add to PATH:
```cmd
setx PATH "%PATH%;C:\path\to\pass-the-salt"
```

> Replace with your actual path, open new terminal to apply.

Verify:
```cmd
where pts
pts -h
```

Encrypting:
```cmd
pts encrypt -i secret.txt
```

Decrypting:
```cmd
pts decrypt -i secret.encrypted.txt
```

Help:
```cmd
pts -h
```

Encrypt a file (prompts for password):
```cmd
pts encrypt -i secret.txt --iter 10000
```

Encrypt a folder (zips first by default):
```cmd
pts encrypt -i my_folder
```

Decrypt (auto-extracts archives):
```cmd
pts decrypt -i my_folder.encrypted.zip --iter 10000
```

Provide password non-interactively (use with care):
```cmd
pts encrypt -i secret.txt -p "My$up3rPass" --iter 10000
```

Use a custom OpenSSL path:
```cmd
pts encrypt -i data.bin --openssl "C:\Program Files\OpenSSL-Win64\bin\openssl.exe"
```

Keep decrypted archive without extracting:
```cmd
pts decrypt -i backup.encrypted.tar.gz --no-extract
```

Overwrite outputs when they exist:
```cmd
pts encrypt -i secret.txt -f
```

Delete source after success (no prompt):
```cmd
pts encrypt -i secret.txt --delete-source
```

Environment variable for password:
```cmd
set PTS_PASSWORD=My$up3rPass
pts encrypt -i file.txt
set PTS_PASSWORD=
```

## 🧭 Output naming

- Files: `name.ext` -> `name.encrypted.ext`
- Multi-ext: `archive.tar.gz` -> `archive.encrypted.tar.gz`
- No ext: `name` -> `name.encrypted`
- Folders: default `name.encrypted.zip` (use `--archive tar.gz` for `name.encrypted.tar.gz`)
- Decrypt default strips `.encrypted` (or legacy `.pts`) automatically

## 🗑️ Delete source (optional)

After successful encryption, pts can prompt to delete the original file with a single key (`y`/`n`). This performs a regular filesystem deletion.

Skip the prompt by adding `--delete-source` to remove the input immediately after encryption.

## 🛤️ Add `pts` to PATH (Windows cmd.exe)

Temporary (current terminal only):
```cmd
set PATH=%PATH%;C:\Users\Username\Documents\GitHub\pass-the-salt
```

Persistent (User PATH):
```cmd
setx PATH "%PATH%;C:\Users\Username\Documents\GitHub\pass-the-salt"
```

Then open a new cmd window and verify:
```cmd
where pts
pts -h
```

System-wide (requires Admin):
```cmd
setx /M PATH "%PATH%;C:\Users\Username\Documents\GitHub\pass-the-salt"
```

Notes:
- `pts` resolves to `pts.bat` when `.BAT` is in `PATHEXT` (typical on Windows); check with `echo %PATHEXT%`.
- `setx` modifies the environment for future sessions; open a new terminal to see changes.

## 📝 Changelog

See [CHANGELOG.md](./CHANGELOG.md)

## 🍏 macOS setup

Install OpenSSL (Homebrew recommended). The system `openssl` may be LibreSSL:

```bash
brew install openssl@3
```

Use OpenSSL 3 (choose one):

```bash
# Add to PATH for current shell session
export PATH="$(brew --prefix openssl@3)/bin:$PATH"

# Or pass explicitly per run
python3 /path/to/pts.py encrypt -i secret.txt --iter 10000 --openssl "$(brew --prefix openssl@3)/bin/openssl"
```

Make `pts` a command:

```bash
chmod +x /path/to/pts.py
sudo ln -s /path/to/pts.py /usr/local/bin/pts  # or use ~/bin and add to PATH
```

Verify:

```bash
pts -h
pts encrypt -i secret.txt --iter 10000
openssl version  # should show OpenSSL 1.1.1+ or 3.x
```

## 🐧 Linux setup

Install OpenSSL via your package manager:

```bash
# Debian/Ubuntu
sudo apt-get update && sudo apt-get install -y openssl

# Fedora
sudo dnf install -y openssl

# Arch
sudo pacman -S --noconfirm openssl
```

Make `pts` a command:

```bash
chmod +x /path/to/pts.py
sudo ln -s /path/to/pts.py /usr/local/bin/pts  # or use ~/.local/bin and add to PATH
```

Verify:

```bash
pts -h
pts encrypt -i secret.txt --iter 10000
openssl version
```

Notes:
- If your default `openssl` is too old or LibreSSL, install a newer OpenSSL and pass it via `--openssl`.
- On macOS/Linux, the delete prompt accepts `y`/`n` but requires Enter (no single-key getch).

