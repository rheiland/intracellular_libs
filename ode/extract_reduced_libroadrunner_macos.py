#!/usr/bin/env python3
"""Create a reduced libroadrunner zip directly from a full macOS release zip.

Takes only what is needed to use the C API, under a top-level "roadrunner/":
    roadrunner/LICENSE.txt
    roadrunner/include/rr/...                  all headers, except EXCLUDE
    roadrunner/include/rr/C -> .               symlink (not in the release)
    roadrunner/lib/libroadrunner_c_api.dylib

Usage:
    python extract_reduced.py release.zip [-o reduced.zip]
"""

import argparse
import stat
import sys
import time
import zipfile
from pathlib import Path, PurePosixPath

TOP = "roadrunner"
HEADERS = "include/rr/"
LIBRARY = "lib/libroadrunner_c_api.dylib"
LICENSE = "LICENSE.txt"

# Headers added in 2.11.0 that are not in roadrunner_macos_arm64.zip.
# Empty this set to include every header.
EXCLUDE = {
    "include/rr/SundialsLogger.h",
    "include/rr/llvm/LLJitSectionMemory.h",
    "include/rr/llvm/ResetRateRuleStoichCodeGen.h",
}


def extract_reduced(release, output):
    now = time.localtime()[:6]

    with zipfile.ZipFile(release) as rel:
        files = [e for e in rel.infolist()
                 if not e.is_dir() and e.filename not in EXCLUDE
                 and (e.filename.startswith(HEADERS) or e.filename in (LIBRARY, LICENSE))]

        names = {e.filename for e in files}
        for required in (LIBRARY, LICENSE):
            if required not in names:
                sys.exit(f"Error: {required} not found in {release}")
        if names == {LIBRARY, LICENSE}:
            sys.exit(f"Error: no {HEADERS} headers found in {release}")

        # Every parent directory of the files; sorting puts parents first
        dirs = sorted({str(parent) + "/"
                       for name in names
                       for parent in PurePosixPath(TOP, name).parents
                       if str(parent) != "."})

        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as out:
            for name in dirs:
                info = zipfile.ZipInfo(name, now)
                info.create_system = 3  # Unix
                info.external_attr = (stat.S_IFDIR | 0o755) << 16 | 0x10
                out.writestr(info, b"")

            for e in files:
                info = zipfile.ZipInfo(f"{TOP}/{e.filename}", e.date_time)
                info.create_system = e.create_system
                info.external_attr = e.external_attr  # keep permissions
                info.compress_type = zipfile.ZIP_DEFLATED
                out.writestr(info, rel.read(e))

            # Symlink include/rr/C -> .
            info = zipfile.ZipInfo(f"{TOP}/{HEADERS}C", now)
            info.create_system = 3
            info.external_attr = (stat.S_IFLNK | 0o755) << 16
            out.writestr(info, b".")

            count = len(out.infolist())

    print(f"Wrote {output}: {count} entries, {output.stat().st_size / 1e6:.1f} MB")


def main():
    parser = argparse.ArgumentParser(
        description="Create a reduced libroadrunner zip from a full macOS release zip.")
    parser.add_argument("release", type=Path, help="full release zip")
    parser.add_argument("-o", "--output", type=Path, default=Path("reduced.zip"))
    args = parser.parse_args()

    if args.output.resolve() == args.release.resolve():
        parser.error("output must not overwrite the release zip")

    extract_reduced(args.release, args.output)


if __name__ == "__main__":
    main()
