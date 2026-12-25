"""Build, verify and package this release as BPS patch + README zip.

    python -X utf8 tools/release.py --version 1.0-rc1 [--force] [--skip-qa]

Writes gitignored release/Animal_Breeder_4_ES_v<version>.bps and .zip.
The zip holds only the patch and README.md; no ROM is copied into release/.
Never publishes or uploads anything.
"""
import argparse
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-X", "utf8"]
GAME = "Animal_Breeder_4_ES"
ORIGINAL = ROOT / "rom" / "Animal Breeder 4 (Japan).gbc"
BUILT = ROOT / "build" / "Animal Breeder 4 ES.gbc"
BUILT_BPS = ROOT / "build" / "Animal Breeder 4 ES.bps"
README = ROOT / "README.md"


def run(name, cmd):
    print(f"== {name}", flush=True)
    r = subprocess.run([str(c) for c in cmd], cwd=ROOT)
    if r.returncode:
        sys.exit(f"release stopped at {name}: exit {r.returncode}")


def sums(path):
    data = Path(path).read_bytes()
    return len(data), f"{zlib.crc32(data) & 0xFFFFFFFF:08X}", hashlib.sha1(data).hexdigest(), hashlib.md5(data).hexdigest().upper()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", required=True, help="version label, e.g. 1.0-rc1")
    ap.add_argument("--force", action="store_true", help="overwrite existing release files for this version")
    ap.add_argument("--skip-qa", action="store_true", help="skip cold-boot QA checks (iteration only, not a release)")
    a = ap.parse_args(argv)

    out_dir = ROOT / "release"
    out_dir.mkdir(exist_ok=True)
    stem = f"{GAME}_v{a.version}"
    patch = out_dir / f"{stem}.bps"
    zpath = out_dir / f"{stem}.zip"
    existing = [p for p in (patch, zpath) if p.exists()]
    if existing and not a.force:
        sys.exit(f"{', '.join(p.name for p in existing)} already exist: pick a new --version or --force")

    # Build and verification chain. The cold-boot checks build again and use
    # the same source dump, so this covers the actual release candidate.
    run("build", PY + ["tools/build.py"])
    run("identity", PY + ["tools/identity.py"])
    run("text", PY + ["tools/text.py"])
    run("batches", PY + ["tools/batches.py", "check"])
    run("species cached", PY + ["tools/species_qa.py", "--cached"])
    if not a.skip_qa:
        run("general cold boot", PY + ["tools/general_qa.py"])
        run("live names", PY + ["tools/names_qa.py", "--cached"])
        run("player/animal cold boot", PY + ["tools/qa.py"])
        run("gameplay cold boot", PY + ["tools/gameplay_qa.py"])
    else:
        print("--skip-qa: cold-boot checks skipped; this is not a release candidate")

    if not ORIGINAL.is_file():
        sys.exit(f"missing {ORIGINAL.relative_to(ROOT)}")
    if not BUILT.is_file() or not BUILT_BPS.is_file():
        sys.exit("missing build outputs; run tools/build.py")

    # Verify README release metadata matches the candidate build so the zip
    # README cannot ship stale hashes.
    base_size, base_crc, base_sha, base_md5 = sums(ORIGINAL)
    built_size, built_crc, built_sha, built_md5 = sums(BUILT)
    readme_text = README.read_text(encoding="utf8")
    for label, value in [
        ("base CRC32", base_crc), ("base MD5", base_md5), ("base SHA-1", base_sha),
        ("built CRC32", built_crc), ("built MD5", built_md5), ("built SHA-1", built_sha),
        ("version", f"v{a.version}"),
    ]:
        if value not in readme_text:
            sys.exit(f"release stopped at README: {label} {value} not found in README.md")

    # Make a fresh patch straight from the clean base and verify it reproduces
    # the build byte-for-byte; the builder's audit also rejects carried ROM data.
    run("patch", PY + ["tools/bps.py", "make", ORIGINAL, BUILT, patch])
    run("patch audit", PY + ["tools/bps.py", "audit", ORIGINAL, patch])
    sys.path.insert(0, str(ROOT / "tools"))
    import bps
    orig_bytes = ORIGINAL.read_bytes()
    built_bytes = BUILT.read_bytes()
    patch_bytes = patch.read_bytes()
    if bps.apply(orig_bytes, patch_bytes) != built_bytes:
        sys.exit("release stopped at re-apply: patch does not reproduce the build")
    print("== re-apply: patch reproduces build byte-for-byte")

    # The zip has no images or docs folder, so leave those parts out of its README.
    zip_readme = re.sub(r"^## Capturas de pantalla\n.*?(?=^## )", "", readme_text, flags=re.S | re.M)
    zip_readme = re.sub(r"^Para crear el parche.*\n\n", "", zip_readme, flags=re.M)

    # Fixed timestamps keep the release zip reproducible across rebuilds.
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in [(patch.name, patch_bytes), ("README.md", zip_readme.encode("utf8"))]:
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 22, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)
    patch_sha = hashlib.sha1(patch_bytes).hexdigest()
    print(f"release/{patch.name}: {len(patch_bytes):,} bytes, SHA-1 {patch_sha}")
    print(f"release/{zpath.name}: {zpath.stat().st_size:,} bytes (patch + README only)")
    print(f"base:    {base_size:,} bytes, CRC32 {base_crc}, MD5 {base_md5}, SHA-1 {base_sha}")
    print(f"patched: {built_size:,} bytes, CRC32 {built_crc}, MD5 {built_md5}, SHA-1 {built_sha}")


if __name__ == "__main__":
    main()
