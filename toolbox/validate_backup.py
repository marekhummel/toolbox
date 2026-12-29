# Checks if all files in DATA are present in BACKUP

import concurrent.futures as cf
import hashlib
import json
import os
import os.path
import shutil
import sys
from collections.abc import Iterable, Iterator
from fnmatch import fnmatch
from multiprocessing import Lock
from pathlib import Path
from time import perf_counter
from typing import Any

# Check what files in DATA_PATH (excluding IGNORED) are already present in BACKUP_PATH
WINHOME = os.path.expandvars("$WINHOME")
BACKUP_PATH = Path(rf"{WINHOME}/OneDrive/Pictures")
BACKUP_EXCLUDE = ["Misc/Selected NZ", "Scan/Mama"]
DATA_PATH = Path(rf"{WINHOME}/Downloads/Dropbox")
DATA_IGNORED = [
    "**/Thumbs.db",
    "**/.hps-metadata",
    "**/mxfilerelatedcache.mxc2",
    "FOUND.000",
    "System Volume Information",
    ".Spotlight-V100",
]


def get_file_iterator(root: Path, exclude: list[str]) -> Iterator[Path]:
    for currentpath, _, files in root.walk():
        p = Path(currentpath)
        if any(str(p.relative_to(root)).startswith(e) for e in exclude):
            continue
        for f in files:
            yield p / f


def get_hashdict(
    file_path: Path, exclude: list[str], hashlist_path: Path
) -> dict[str | None, Path]:
    print(f"Update hashdict of {file_path}")
    all_files = list(get_file_iterator(file_path, exclude))

    hashlist: dict[Path, str | None] = {}
    if hashlist_path.exists():
        with hashlist_path.open("r") as f:
            hashes = json.load(f)
            hashlist = {p: hashes.get(str(p)) for p in all_files}

    with cf.ProcessPoolExecutor() as executor:
        new_files = [file for file, file_hash in hashlist.items() if file_hash is None]
        for file, file_hash in zip(new_files, executor.map(compute_file_hash, new_files)):
            hashlist[file] = file_hash

    print(f"Created hashlist with {len(hashlist)} entries")
    with hashlist_path.open("w", encoding="utf-8") as f:
        json.dump({str(p): h for p, h in hashlist.items()}, f)

    return {v: k for k, v in hashlist.items()}


def check_duplicates(hashlist_path: Path, output_path: Path) -> dict[str, list[str]]:
    """
    Find duplicate files by hash and save to JSON.
    Returns a dict mapping hashes to lists of file paths that share that hash.
    """
    print(f"Checking for duplicates in {hashlist_path}")

    if not hashlist_path.exists():
        print(f"Hashlist not found: {hashlist_path}")
        return {}

    # Load the hashlist
    with hashlist_path.open("r") as f:
        hashes = json.load(f)

    # Group files by hash
    hash_to_files: dict[str, list[str]] = {}
    for file_path, file_hash in hashes.items():
        if file_hash is None:
            continue
        if file_hash not in hash_to_files:
            hash_to_files[file_hash] = []
        hash_to_files[file_hash].append(file_path)

    # Filter to only keep duplicates (hashes with more than one file)
    duplicates = {h: files for h, files in hash_to_files.items() if len(files) > 1}

    total_duplicate_files = sum(len(files) for files in duplicates.values())
    print(f"Found {len(duplicates)} duplicate hashes affecting {total_duplicate_files} files")

    # Save to JSON
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(duplicates, f, indent=4, separators=(", ", ": "), sort_keys=True)

    return duplicates


def compute_file_hash(file: Path) -> str | None:
    BLOCK_SIZE = 65536  # noqa: N806

    file_hash = hashlib.md5()
    try:
        with file.open("rb") as f:
            fb = f.read(BLOCK_SIZE)
            while len(fb) > 0:
                file_hash.update(fb)
                fb = f.read(BLOCK_SIZE)

        return file_hash.hexdigest()
    except OSError:
        print(f"Hashing failed: {file}")
        return None


def should_ignore(path: Path, data_path: Path, ignored_patterns: list[str]) -> bool:
    rel_path_str = str(path.relative_to(data_path)).replace("\\", "/")

    return any(fnmatch(rel_path_str, pattern) for pattern in ignored_patterns)


def check_data(
    data_path: Path, hashdict: dict[str | None, Path], ignored: list[str]
) -> list[Path]:
    print("Check files")

    lock = Lock()
    total = 0
    not_found = []
    not_found_count = 0
    with cf.ProcessPoolExecutor() as executor:
        for currentpath, _, files in os.walk(data_path):
            current_path_obj = Path(currentpath)

            # Check if current directory should be ignored
            if should_ignore(current_path_obj, data_path, ignored):
                print(f" - {current_path_obj.relative_to(data_path)} is skipped")
                continue

            # Filter out ignored files
            fullfiles = [Path(currentpath) / f for f in files]
            fullfiles = [f for f in fullfiles if not should_ignore(f, data_path, ignored)]

            hashed_files = [
                (f, h)
                for f, h in zip(fullfiles, executor.map(compute_file_hash, fullfiles))
                if h is not None
            ]
            current_not_found = [f for f, file_hash in hashed_files if file_hash not in hashdict]

            with lock:
                total += len(fullfiles)
                not_found_count += len(current_not_found)
                if len(current_not_found) == len(hashed_files) and current_not_found:
                    # not_found.append(f"{currentpath}\\*.*")
                    not_found.append(Path(currentpath))
                else:
                    not_found.extend(current_not_found)

    print(f"{not_found_count} of {total} files not found.")
    return not_found


def copy_not_found(root, files, check_path):
    print("Copy missing data")
    os.mkdir(check_path)

    for f in files:
        target = f.replace(root, check_path)

        if f.endswith("*.*"):
            shutil.copytree(f.replace("*.*", ""), target.replace("*.*", ""), dirs_exist_ok=True)
        else:
            folder = target[: target.rindex("\\")]
            if not os.path.exists(folder):
                os.makedirs(folder)
            shutil.copy2(f, target)


def group_files_old(paths: list[tuple[Path, bool]]) -> dict:
    hierarchy: dict = {}

    # Separate directories from files
    directories = [f for f, is_dir in paths if is_dir]
    files = [f for f, is_dir in paths if not is_dir]

    # Group regular files by their first directory component
    files_by_first_dir: dict[str, list[Path]] = {}
    current_level_files: list[str] = []

    for f in files:
        parts = f.parts
        if len(parts) == 0:
            continue
        elif len(parts) == 1:
            # File at current level
            current_level_files.append(parts[0])
        else:
            # File in subdirectory
            first_dir = parts[0]
            if first_dir not in files_by_first_dir:
                files_by_first_dir[first_dir] = []
            files_by_first_dir[first_dir].append(Path(*parts[1:]))

    # Group directories by their first component
    dirs_by_first_component: dict[str, list[Path]] = {}
    current_level_dirs: list[str] = []

    for d in directories:
        parts = d.parts
        if len(parts) == 0:
            continue
        elif len(parts) == 1:
            # Entire directory at this level is missing
            current_level_dirs.append(parts[0])
        else:
            # Subdirectory
            first_dir = parts[0]
            if first_dir not in dirs_by_first_component:
                dirs_by_first_component[first_dir] = []
            dirs_by_first_component[first_dir].append(Path(*parts[1:]))

    # Add files at current level
    if current_level_files:
        hierarchy["%%files%%"] = sorted(current_level_files)

    # Recursively process subdirectories
    all_subdirs = set(files_by_first_dir.keys()) | set(dirs_by_first_component.keys())

    # Add entire directories that are missing at current level (no subdirs)
    for dir_name in sorted(current_level_dirs):
        if dir_name not in all_subdirs:
            # This directory has no subdirectories, mark it as completely missing
            hierarchy[dir_name] = {"%%files%%": "*.*"}

    # Process subdirectories
    for subdir in sorted(all_subdirs):
        subfiles = files_by_first_dir.get(subdir, [])
        subdirs = dirs_by_first_component.get(subdir, [])
        # Create tuples with is_directory flag
        combined = [(f, False) for f in subfiles] + [(d, True) for d in subdirs]
        sub_hierarchy = group_files(combined)

        # If this directory was marked as having all its direct files missing,
        # add that marker to the hierarchy
        if subdir in current_level_dirs:
            sub_hierarchy["%%files%%"] = "*.*"

        hierarchy[subdir] = sub_hierarchy

    return hierarchy


def group_files(paths: Iterable[tuple[Path, bool]]) -> dict[str, Any]:
    files_key = r"%files%"
    default_all_files = "*.*"
    root: dict[str, Any] = {}

    # 1. Build tree structure
    for path, is_dir in paths:
        parts = path.parts
        if not parts:
            continue

        node = root
        for part in parts[:-1]:
            node = node.setdefault(part, {})

        name = parts[-1]

        if is_dir:
            node.setdefault(name, {})
        else:
            node.setdefault(files_key, []).append(name)

    # 2. Post-process: mark empty directories
    def _mark_empty_dirs(node: dict[str, Any]) -> bool:
        """
        Returns True if this subtree contains any real files.
        """
        has_files = files_key in node and bool(node[files_key])

        for key, child in node.items():
            if key == files_key:
                continue
            if _mark_empty_dirs(child):
                has_files = True

        if not has_files:
            node.setdefault(files_key, [default_all_files])

        return has_files

    _mark_empty_dirs(root)
    return root


def main():
    # Start
    start = perf_counter()
    output_dir = Path(__file__).resolve().parents[1] / "_out" / "backup"
    output_dir.mkdir(parents=True, exist_ok=True)
    hash_path = output_dir / "hashes.json"
    target_path = output_dir / "not_found.json"
    duplicates_path = output_dir / "backup_dups.json"
    check_path = output_dir / "check"

    # Check paths
    if os.path.exists(check_path):
        print("Remove check folder")
        sys.exit(1)

    # Hash backup
    backup_hashes = get_hashdict(BACKUP_PATH, BACKUP_EXCLUDE, hash_path)

    # Check for duplicates in backup
    check_duplicates(hash_path, duplicates_path)
    sys.exit(0)

    # -- DATA
    if not DATA_PATH.exists():
        print("Data path does not exist")
        sys.exit(1)

    # Single test
    # h = compute_file_hash(DATA_PATH / "test.jpg")
    # print(backup_hashes.get(h))
    # sys.exit(0)

    # Check all
    files = check_data(DATA_PATH, backup_hashes, DATA_IGNORED)

    # Copy not found
    # copy_not_found(DATA_PATH, files, check_path)

    # Create lookup
    # Check if directory BEFORE converting to relative path
    relative_files = [(f.relative_to(DATA_PATH), f.is_dir()) for f in files]
    hierarchy = group_files(relative_files)
    with open(target_path, mode="w", encoding="utf-8") as f:
        json.dump(hierarchy, f, indent=4, separators=(", ", ": "), sort_keys=True)

    # Done
    print(perf_counter() - start)


if __name__ == "__main__":
    main()
