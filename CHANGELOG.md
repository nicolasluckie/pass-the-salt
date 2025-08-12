# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2025-08-12

### Added
- 🚀 Initial release with AES-256-CBC + PBKDF2 wrapper
- 🔁 Default PBKDF2 iteration count set to `10000` (be sure to pass `--iter` when decrypting older files if needed)
- 📁 File and folder encryption (folder → archive → encrypt)
- 🔓 Decryption with optional auto-extract
- 🔑 Password input from prompt, arg, or env var `PTS_PASSWORD`
- 🪟 Basic Windows wrapper (`pts.bat`)
- 🗑️ Delete prompt after encryption (single-key `y`/`n` on Windows)
- 🧭 Smart default output naming inserts `.encrypted` before extensions (files, multi-ext, folders)
- 📦 Auto-extract decrypted archives (`.zip`/`.tar.gz`) unless `--no-extract`
- ⚙️ Windows `.bat` wrapper for easy invocation (`pts`)
- 📚 README instructions to add `pts` to PATH (temporary and persistent)
