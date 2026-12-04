"""Create and verify a SHA-256 manifest for a local delivery folder."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import sys
from tempfile import TemporaryDirectory


def portable_name(name):
    return (
        name.isprintable() and "\\" not in name and not PureWindowsPath(name).drive
        and all(part not in {"", ".", ".."} for part in name.split("/"))
    )


def checked_stat(path):
    info = path.lstat()
    attributes = getattr(info, "st_file_attributes", 0)
    if stat.S_ISLNK(info.st_mode) or attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"links and reparse points are outside the manifest scope: {path.name}")
    return info


def raise_walk_error(error):
    raise error


def file_stamp(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def inventory(root, manifest_path=None):
    if not stat.S_ISDIR(checked_stat(root).st_mode):
        raise ValueError(f"expected a folder: {root}")
    files = {}
    for parent, dirs, names in os.walk(root, onerror=raise_walk_error, followlinks=False):
        directory = Path(parent)
        for name in dirs:
            checked_stat(directory / name)
        for name in names:
            path = directory / name
            info = checked_stat(path)
            if path == manifest_path:
                continue
            if not stat.S_ISREG(info.st_mode):
                raise ValueError(f"expected a regular file: {name}")
            relative = path.relative_to(root).as_posix()
            if not portable_name(relative):
                raise ValueError(f"unsupported relative path: {relative!r}")
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            if file_stamp(info) != file_stamp(checked_stat(path)):
                raise ValueError(f"file changed during hashing: {relative}")
            files[relative] = digest
    return files


def unique_keys(pairs):
    values = {}
    for name, value in pairs:
        if name in values:
            raise ValueError(f"duplicate manifest key: {name!r}")
        values[name] = value
    return values


def read_manifest(path):
    if not stat.S_ISREG(checked_stat(path).st_mode):
        raise ValueError("expected a regular manifest file")
    with path.open(encoding="utf-8-sig") as stream:
        data = json.load(stream, object_pairs_hook=unique_keys)
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1:
        raise ValueError("unsupported manifest version")
    if data.get("algorithm") != "sha256" or not isinstance(data.get("files"), dict):
        raise ValueError("expected a SHA-256 file map")
    for name, digest in data["files"].items():
        if not portable_name(name) or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError(f"invalid manifest entry: {name!r}")
    return data["files"]


def create_manifest(root, destination):
    if destination.exists() or destination.is_symlink():
        raise ValueError("manifest destination already exists; choose a new file")
    files = inventory(root, destination)
    payload = {"version": 1, "algorithm": "sha256", "files": dict(sorted(files.items()))}
    content = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    stream = destination.open("x", encoding="utf-8", newline="\n")
    try:
        with stream:
            stream.write(content)
    except (OSError, UnicodeError):
        destination.unlink(missing_ok=True)
        raise
    return len(files)


def verify(root, manifest):
    before = read_manifest(manifest)
    after = inventory(root, manifest)
    return {
        "added": sorted(after.keys() - before.keys()),
        "changed": sorted(key for key in before.keys() & after.keys() if before[key] != after[key]),
        "missing": sorted(before.keys() - after.keys()),
    }, len(before)


def demo():
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        drawing = folder / "bracket.txt"
        drawing.write_bytes(b"revision A\n")
        (folder / "notes.txt").write_bytes(b"review copy\n")
        manifest = folder / "manifest.json"
        create_manifest(folder, manifest)
        drawing.write_bytes(b"revision B\n")
        (folder / "notes.txt").unlink()
        (folder / "assembly.txt").write_bytes(b"assembly notes\n")
        return verify(folder, manifest)


def render(changes, count):
    if not any(changes.values()):
        return f"Verified {count} file(s)."
    return "\n".join(f"{status:7}  {name}" for status, names in changes.items() for name in names)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="compare two synthetic revisions in a temporary folder")
    parser.add_argument("--json", action="store_true", help="emit a JSON result")
    commands = parser.add_subparsers(dest="command")
    for name, help_text in (("create", "write a new manifest"), ("verify", "compare a folder with its manifest")):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("folder", type=Path)
        command.add_argument("manifest", type=Path)
        command.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="emit a JSON result")
    args = parser.parse_args(argv)
    if args.demo == bool(args.command):
        parser.error("choose create, verify, or --demo")
    try:
        if args.demo:
            changes, count = demo()
        else:
            folder = Path(os.path.abspath(args.folder))
            manifest = Path(os.path.abspath(args.manifest))
            if args.command == "create":
                count = create_manifest(folder, manifest)
                print(json.dumps({"files": count}) if args.json else f"Recorded {count} file(s).")
                return 0
            changes, count = verify(folder, manifest)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"handoff-check: {exc}\n")
    print(json.dumps(changes, indent=2) if args.json else render(changes, count))
    return int(not args.demo and any(changes.values()))


if __name__ == "__main__":
    sys.exit(main())
