#!/usr/bin/env python3
"""
Pass the Salt (pts.py)

An OpenSSL encryption/decryption wrapper for files and folders using AES-256-CBC
with PBKDF2 key derivation.

Features:
- Encrypt/decrypt single files and folders (folders are archived before encrypting)
- AES-256-CBC with -salt and -pbkdf2
- Iteration count configurable (default: 10000)
- Password from prompt, argument, or env var PTS_PASSWORD
- Auto-extract decrypted archives (zip or tar.gz) unless --no-extract
- Safe defaults and friendly errors on Windows

Requirements:
- OpenSSL command-line tool available on PATH ("openssl").
  On Windows, you can install via:
    - Chocolatey: choco install openssl
    - Winget: winget install ShiningLight.OpenSSL
    - Or download installer from slproweb.com

Usage examples:
  Encrypt a file:
    pts.py encrypt -i secret.txt

  Encrypt a folder (zips it first):
    pts.py encrypt -i my_folder

  Decrypt (auto extracts if the result is an archive):
    pts.py decrypt -i my_folder.zip.pts

  Provide password non-interactively (be mindful of history exposure):
    pts.py encrypt -i secret.txt -p "My$up3rPass" --iter 10000

Note: Decryption requires the same iteration count used at encryption.
"""
from __future__ import annotations

import argparse
import getpass
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
import tarfile
from pathlib import Path
from typing import Optional, Tuple
try:
    import msvcrt  # Windows single-key input
except ImportError:
    msvcrt = None  # type: ignore

DEFAULT_ITER = 10000
DEFAULT_EXT = ".pts"  # legacy support; not used for new default names
ARCHIVE_ZIP = "zip"
ARCHIVE_TGZ = "tar.gz"

class PtsError(Exception):
    pass


def which_openssl(explicit: Optional[str]) -> str:
    if explicit:
        cand = Path(explicit)
        if cand.exists():
            return str(cand)
        raise PtsError(f"OpenSSL not found at provided path: {explicit}")
    exe = shutil.which("openssl")
    if exe:
        return exe
    raise PtsError(
        "OpenSSL CLI not found in PATH. Install it and ensure 'openssl' is available.\n"
        "Windows options: Chocolatey 'choco install openssl' or Winget 'winget install ShiningLight.OpenSSL'."
    )


def check_openssl(openssl_path: str, verbose: bool = False) -> None:
    try:
        res = subprocess.run([openssl_path, "version"], capture_output=True, text=True, check=True)
        if verbose:
            print(res.stdout.strip())
    except subprocess.CalledProcessError as e:
        raise PtsError(f"Failed to run OpenSSL: {e.stderr or e.stdout}")


def read_password(provided: Optional[str], ask: bool) -> str:
    env_pw = os.environ.get("PTS_PASSWORD")
    if provided:
        return provided
    if env_pw:
        return env_pw
    if ask:
        pw1 = getpass.getpass("Enter password: ")
        pw2 = getpass.getpass("Confirm password: ")
        if pw1 != pw2:
            raise PtsError("Passwords do not match.")
        if not pw1:
            raise PtsError("Password cannot be empty.")
        return pw1
    # Default for decrypt: prompt once; for encrypt without -p, prompt twice.
    return getpass.getpass("Enter password: ")


def ensure_writable_output(path: Path, force: bool) -> None:
    if path.exists():
        if not force:
            raise PtsError(f"Output already exists: {path}. Use --force to overwrite.")
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
    parent = path.parent
    parent.mkdir(parents=True, exist_ok=True)


def make_archive_from_dir(src_dir: Path, fmt: str, tmpdir: Path) -> Tuple[Path, str]:
    base_name = src_dir.name
    if fmt == ARCHIVE_ZIP:
        archive_path = tmpdir / f"{base_name}.zip"
        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for root, _, files in os.walk(src_dir):
                for f in files:
                    fp = Path(root) / f
                    arcname = fp.relative_to(src_dir.parent)
                    # Store paths under the folder name (e.g., my_folder/...) for nicer extraction
                    zf.write(fp, arcname=arcname)
        return archive_path, "zip"
    elif fmt == ARCHIVE_TGZ:
        archive_path = tmpdir / f"{base_name}.tar.gz"
        with tarfile.open(archive_path, "w:gz") as tf:
            tf.add(src_dir, arcname=src_dir.name)
        return archive_path, "tar.gz"
    else:
        raise PtsError(f"Unsupported archive format: {fmt}")


def is_archive(path: Path) -> Optional[str]:
    try:
        if zipfile.is_zipfile(path):
            return "zip"
    except (OSError, zipfile.BadZipFile):
        return None
    try:
        if tarfile.is_tarfile(path):
            return "tar"
    except (OSError, tarfile.TarError):
        return None
    return None


def default_encrypt_output(input_path: Path, archive_fmt: Optional[str]) -> Path:
    """Derive default output name by inserting '.encrypted' before the first extension.

    Examples:
      file.txt -> file.encrypted.txt
      archive.tar.gz -> archive.encrypted.tar.gz
      noext -> noext.encrypted
      folder (zip) -> folder.encrypted.zip
    """
    parent = input_path.parent
    if input_path.is_dir():
        if archive_fmt == ARCHIVE_TGZ:
            return parent / f"{input_path.name}.encrypted.tar.gz"
        # default zip
        return parent / f"{input_path.name}.encrypted.zip"

    name = input_path.name
    suffixes = input_path.suffixes
    if suffixes:
        root = name[: -sum(len(s) for s in suffixes)]
        return parent / f"{root}.encrypted{''.join(suffixes)}"
    else:
        return parent / f"{name}.encrypted"


def default_decrypt_output(input_path: Path) -> Path:
    """Derive default output name for decrypt.

    - If name contains '.encrypted.' remove the first occurrence to restore original name
      e.g., file.encrypted.txt -> file.txt, archive.encrypted.tar.gz -> archive.tar.gz
    - If name endswith '.encrypted', strip it -> file
    - If legacy '.pts' exists, strip it
    - Else, append '.dec'
    """
    parent = input_path.parent
    name = input_path.name
    if name.endswith(DEFAULT_EXT):
        return parent / name[: -len(DEFAULT_EXT)]
    if ".encrypted." in name:
        return parent / name.replace(".encrypted.", ".", 1)
    if name.endswith(".encrypted"):
        return parent / name[: -len(".encrypted")]
    return parent / f"{name}.dec"


def run_openssl_enc(openssl: str, in_path: Path, out_path: Path, password: str, iter_count: int, decrypt: bool, verbose: bool) -> None:
    ensure_writable_output(out_path, force=True)  # we'll manage overwrite policy earlier
    cmd = [
        openssl,
        "enc",
        "-aes-256-cbc",
        "-salt",
        "-pbkdf2",
        "-iter",
        str(iter_count),
        "-md",
        "sha256",
        "-in",
        str(in_path),
        "-out",
        str(out_path),
        "-pass",
        "stdin",
    ]
    if decrypt:
        cmd.insert(2, "-d")
    if verbose:
        print("Running:", " ".join(cmd[:-2] + ["stdin_password"]))
    # Use Popen to write password on stdin securely
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    stdout, stderr = proc.communicate(password + "\n")
    if verbose and stdout:
        print(stdout)
    if proc.returncode != 0:
        # Clean up possibly created, but invalid, output
        try:
            if out_path.exists():
                out_path.unlink()
        except (OSError, PermissionError):
            pass
        raise PtsError(f"OpenSSL failed (code {proc.returncode}): {stderr.strip() or stdout.strip()}")


def _prompt_yes_no_single_key(message: str) -> bool:
    """Prompt user for y/n using single keypress where supported.

    Returns True for 'y'/'Y', False for 'n'/'N'. Keeps asking until valid.
    """
    while True:
        print(message, end="", flush=True)
        ch: Optional[str] = None
        if msvcrt is not None:
            b = msvcrt.getch()
            # Handle special keys (arrows etc.) which start with b'\xe0' or b'\x00'
            if b in (b"\xe0", b"\x00"):
                _ = msvcrt.getch()
                continue
            try:
                ch = b.decode(errors="ignore")
            except UnicodeDecodeError:
                ch = None
        else:
            # Fallback: requires Enter
            try:
                ch = input().strip()[:1]
            except EOFError:
                ch = None
        if not ch:
            print()
            continue
        if ch.lower() == "y":
            print("y")
            return True
        if ch.lower() == "n":
            print("n")
            return False
        # invalid, loop again with a newline
        print()


def encrypt(args: argparse.Namespace) -> int:
    src = Path(args.input).expanduser().resolve()
    if not src.exists():
        raise PtsError(f"Input not found: {src}")

    openssl = which_openssl(args.openssl)
    check_openssl(openssl, args.verbose)

    if args.output:
        out_path = Path(args.output).expanduser().resolve()
    else:
        # Match default output name to chosen archive format when input is a directory
        out_path = default_encrypt_output(src, args.archive if src.is_dir() else None)

    if out_path.exists() and not args.force:
        raise PtsError(f"Output already exists: {out_path}. Use --force to overwrite.")

    temp_archive: Optional[Path] = None
    try:
        input_for_enc = src
        if src.is_dir():
            with tempfile.TemporaryDirectory(prefix="pts_") as td:
                tmpdir = Path(td)
                archive_path, kind = make_archive_from_dir(src, args.archive, tmpdir)
                # Move archive to a persistent temp path to survive context until encryption completes
                with tempfile.NamedTemporaryFile(prefix=f"{src.name}_", suffix=archive_path.suffix, delete=False) as ntf:
                    temp_archive = Path(ntf.name)
                shutil.copy2(archive_path, temp_archive)
            input_for_enc = temp_archive

        password = read_password(args.password, ask=not bool(args.password))
        ensure_writable_output(out_path, force=True)
        run_openssl_enc(openssl, input_for_enc, out_path, password, args.iter, decrypt=False, verbose=args.verbose)

        if args.delete_source:
            # Honor explicit flag: delete immediately without prompt
            if src.is_file():
                src.unlink()
            else:
                shutil.rmtree(src)
        else:
            # Offer simple delete for single files only
            if src.is_file():
                if _prompt_yes_no_single_key(f"Delete source file '{src.name}'? (y/n): "):
                    try:
                        src.unlink()
                    except Exception as e:
                        raise PtsError(f"Failed to delete source file: {e}")
        if args.verbose:
            print(f"Encrypted -> {out_path}")
        return 0
    finally:
        if temp_archive and temp_archive.exists():
            try:
                temp_archive.unlink()
            except (OSError, PermissionError):
                pass


def extract_if_archive(path: Path, no_extract: bool, force: bool, verbose: bool) -> Optional[Path]:
    if no_extract:
        return None
    kind = is_archive(path)
    if not kind:
        return None
    dest_dir = path.with_suffix("")  # remove one extension (e.g., .zip -> folder)
    # Special-case .tar.gz -> remove both suffixes
    if path.name.endswith(".tar.gz"):
        dest_dir = path.with_suffix("")  # removes .gz
        dest_dir = dest_dir.with_suffix("")  # removes .tar
    if dest_dir.exists():
        if not force:
            raise PtsError(f"Destination exists: {dest_dir}. Use --force to overwrite.")
        shutil.rmtree(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)

    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path, "r") as zf:
            zf.extractall(dest_dir)
    elif tarfile.is_tarfile(path):
        with tarfile.open(path, "r:*") as tf:
            tf.extractall(dest_dir)
    else:
        return None

    try:
        path.unlink()
    except Exception:
        pass
    if verbose:
        print(f"Extracted archive to {dest_dir} and removed {path.name}")
    return dest_dir


def decrypt(args: argparse.Namespace) -> int:
    src = Path(args.input).expanduser().resolve()
    if not src.exists():
        raise PtsError(f"Input not found: {src}")

    openssl = which_openssl(args.openssl)
    check_openssl(openssl, args.verbose)

    if args.output:
        out_path = Path(args.output).expanduser().resolve()
    else:
        out_path = default_decrypt_output(src)

    if out_path.exists() and not args.force:
        raise PtsError(f"Output already exists: {out_path}. Use --force to overwrite.")

    # For decrypt: prompt once if no password provided/env
    password = read_password(args.password, ask=False)

    ensure_writable_output(out_path, force=True)
    run_openssl_enc(openssl, src, out_path, password, args.iter, decrypt=True, verbose=args.verbose)

    extracted = extract_if_archive(out_path, args.no_extract, args.force, args.verbose)

    if args.delete_source:
        src.unlink()

    if args.verbose:
        if extracted:
            print(f"Decrypted -> {extracted}")
        else:
            print(f"Decrypted -> {out_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="pts",
        description="Pass the Salt: OpenSSL AES-256-CBC + PBKDF2 wrapper for files and folders",
    )
    p.add_argument("-v", "--verbose", action="store_true", help="Verbose output")
    sub = p.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("-i", "--input", required=True, help="Input file or folder")
    common.add_argument("-o", "--output", help="Output path (file or folder)")
    common.add_argument("-p", "--password", help="Password (discouraged on shared systems)")
    common.add_argument("--iter", type=int, default=DEFAULT_ITER, help=f"PBKDF2 iteration count (default {DEFAULT_ITER})")
    common.add_argument("--openssl", help="Path to openssl executable (optional)")
    common.add_argument("-f", "--force", action="store_true", help="Overwrite outputs if they exist")
    common.add_argument("--delete-source", action="store_true", help="Delete the input after successful operation")

    p_enc = sub.add_parser("encrypt", parents=[common], help="Encrypt a file or folder")
    p_enc.add_argument(
        "-a",
        "--archive",
        choices=[ARCHIVE_ZIP, ARCHIVE_TGZ],
        default=ARCHIVE_ZIP,
        help="Archive format for folders (default: zip)",
    )

    p_dec = sub.add_parser("decrypt", parents=[common], help="Decrypt a file")
    p_dec.add_argument("--no-extract", action="store_true", help="Do not auto-extract if output is an archive")

    return p


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "encrypt":
            return encrypt(args)
        elif args.command == "decrypt":
            return decrypt(args)
        else:
            parser.print_help()
            return 2
    except PtsError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Aborted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
