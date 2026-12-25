"""Download named public Companies House releases without credentials or extraction."""

import argparse
import re
import subprocess
import zipfile
from datetime import date
from pathlib import Path

from .bulk import checksum, emit, private, require

ROOT = "https://download.companieshouse.gov.uk/"


def download(folder, filename, expected=None):
    require(
        bool(
            re.fullmatch(
                r"(?:Accounts_Bulk_Data-|BasicCompanyDataAsOneFile-|psc-snapshot-)\d{4}-\d\d-\d\d(?:_\d+of\d+)?\.zip",
                filename,
            )
        ),
        "unexpected release name",
    )
    dest = folder / filename
    tmp = dest.with_suffix(".zip.part")
    if dest.exists():
        h = checksum(dest)
        require(zipfile.is_zipfile(dest) and (not expected or h == expected), "invalid cached file")
        emit("cached", file=filename, sha256=h)
        return
    with tmp.open("xb") as f:
        try:
            private(tmp)
            subprocess.run(
                [
                    "curl",
                    "--fail",
                    "--silent",
                    "--show-error",
                    "--retry",
                    "2",
                    "--connect-timeout",
                    "20",
                    "--max-time",
                    "1800",
                    "--proto",
                    "=https",
                    ROOT + filename,
                ],
                stdout=f,
                check=True,
            )
            f.flush()
            h = checksum(tmp)
            require(zipfile.is_zipfile(tmp) and (not expected or h == expected), "invalid archive")
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    tmp.rename(dest)
    emit("downloaded", file=filename, sha256=h)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--register", type=date.fromisoformat)
    p.add_argument("--psc-parts", type=int, default=0)
    p.add_argument("--accounts", nargs="+", type=date.fromisoformat, default=[])
    args = p.parse_args()
    args.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    if args.psc_parts and not args.register:
        p.error("PSC requires --register")
    if args.register:
        download(args.folder, f"BasicCompanyDataAsOneFile-{args.register}.zip")
        for part in range(1, args.psc_parts + 1):
            download(args.folder, f"psc-snapshot-{args.register}_{part}of{args.psc_parts}.zip")
    for stamp in args.accounts:
        download(args.folder, f"Accounts_Bulk_Data-{stamp}.zip")


if __name__ == "__main__":
    main()
