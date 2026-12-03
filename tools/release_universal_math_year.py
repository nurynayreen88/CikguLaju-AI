"""Release a locked ordinary Mathematics archive via the universal publisher.

Only an explicitly approved single year is eligible. The caller must provide
the exact approved archive SHA. No 5P pilot, DPK, DLP or other subject is touched.
This entry point does not start automatically or change any delivery route.
"""
import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.import_materials_private_archive import source_archive
from tools.import_materials_universal import PrivateStorage
from tools.publish_materials_universal import publish
from tools.stage_universal_math_once import ROOT, PREFIX, manifest_for
from web.universal_material_catalog_store import CatalogStore

def release_year(year, approved_sha, storage, store):
    if type(year) is not int or year not in range(2, 7):
        raise ValueError("Ordinary Mathematics SK year required")
    sources = json.loads((ROOT / "config/universal_math_drive_sources_20261203.json").read_text())["sources"]
    spec = sources[year - 2]
    if approved_sha != spec["sha256"]:
        raise ValueError("Exact archive approval required")
    count = 111 if year <= 3 else 117
    with TemporaryDirectory(prefix="math-universal-release-") as td:
        root = Path(td)
        archive = root / "source.zip"
        source = ("materials-universal/source-archives/" + approved_sha + ".zip"
                  if year == 2 else PREFIX + f"tahun-{year}.zip")
        source_archive(storage, source, spec["size"], approved_sha, archive)
        path = manifest_for(archive, spec, year, count, "rph", root)
        manifest = json.loads(path.read_text())
        # New identities only, or idempotent re-release of exactly the same bytes.
        # Replacing an existing different version requires separate approval.
        for item in manifest["items"]:
            item["approved"] = True
            item["expected_active_sha256"] = None
        path.write_text(json.dumps(manifest), encoding="utf-8")
        return publish(path, storage, store)

def release_only_when_approved():
    """Optional startup release, never inferred from staging success."""
    if os.getenv("CIKGULAJU_UNIVERSAL_MATH_RELEASE_APPROVED") != "YES":
        return
    # Explicit year:archive_digest pairs supplied by the operator.
    requested = os.getenv("CIKGULAJU_UNIVERSAL_MATH_RELEASES", "")
    if not requested:
        return
    plan = []
    for token in requested.split(","):
        year, sep, digest = token.partition(":")
        if sep != ":" or year not in ("2", "3", "4", "5", "6"):
            raise ValueError("Invalid release plan")
        plan.append((int(year), digest))
    if len({year for year, _ in plan}) != len(plan):
        raise ValueError("Duplicate release year")
    specs = json.loads((ROOT / "config/universal_math_drive_sources_20261203.json").read_text())["sources"]
    if any(digest != specs[year - 2]["sha256"] for year, digest in plan):
        raise ValueError("Invalid archive lock")
    secret = os.environ.get("SUPABASE_SECRET_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    storage, store = PrivateStorage(secret), CatalogStore(secret)
    for year, digest in plan:
        try:
            held = release_year(year, digest, storage, store)
            print(f"UNIVERSAL_MATH_RELEASE year={year} held={held}", flush=True)
        except Exception as exc:
            print(f"UNIVERSAL_MATH_RELEASE_FAILED year={year} type={type(exc).__name__}", flush=True)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, choices=range(2, 7), required=True)
    parser.add_argument("--approved-archive-sha", required=True)
    parser.add_argument("--publish", action="store_true", required=True)
    args = parser.parse_args()
    secret = os.environ.get("SUPABASE_SECRET_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    held = release_year(args.year, args.approved_archive_sha, PrivateStorage(secret), CatalogStore(secret))
    raise SystemExit(1 if held else 0)

if __name__ == "__main__":
    main()
