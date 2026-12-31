#!/usr/bin/env python3
"""Standalone SQLite block-pruning & compaction for external NyxSynth validators.

Designed for operators running the official Compose kit (`nyx-ext-validator` with
`nyx_val_data` mounted at `/data`). Zero third-party dependencies (Python 3.8+
stdlib only).

Safety guarantees:
- Leaves the container running when DB size is below `--min-gb` or in `--dry-run`.
- Stops the validator cleanly, copies 100% of state tables (accounts, kv_state,
  tx_records, identity_state, own_votes, genome_history, slashing_log, etc.) plus
  genesis (height <= 1) and the latest `--keep-blocks` blocks into a fresh DB.
- Verifies exact row counts for every state table and runs `PRAGMA quick_check`
  before swapping out the old DB file.
- Preserves file ownership/permissions (e.g. non-root container UID/GID) and
  always restarts the container in a `finally` block.

Example cron (daily at 03:30 UTC, compacts only once DB exceeds 8 GB):
    30 3 * * * /usr/bin/python3 /opt/nyx-validator/compact-validator-db.py --keep-blocks 5000 --min-gb 8.0 >> /var/log/nyx-compact.log 2>&1
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Optional


def _sql_quote_path(path: Path) -> str:
    return "'" + str(path).replace("'", "''") + "'"


def _resolve_db_path(container: str, explicit_db: Optional[str]) -> Path:
    if explicit_db:
        return Path(explicit_db)

    proc = subprocess.run(
        ["docker", "inspect", container],
        check=True,
        capture_output=True,
        text=True,
    )
    info = json.loads(proc.stdout)
    if not info:
        raise RuntimeError(f"Container {container!r} not found")

    mounts = info[0].get("Mounts", [])
    data_source: Optional[Path] = None
    for m in mounts:
        if m.get("Destination") == "/data" and m.get("Source"):
            data_source = Path(m["Source"])
            break
    if data_source is None:
        raise RuntimeError(
            f"Could not find /data mount on container {container!r}; pass --db-path explicitly"
        )

    direct = data_source / "bcp.db"
    if direct.exists():
        return direct
    matches = sorted(data_source.glob("*/bcp.db"))
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise RuntimeError(
            f"Multiple bcp.db files found under {data_source}: {matches}; pass --db-path explicitly"
        )
    raise RuntimeError(f"No bcp.db found under {data_source}; pass --db-path explicitly")


def compact_sqlite_db(db_path: Path, keep_blocks: int) -> tuple[int, int, int]:
    """Compact `db_path` in place via sibling temp DB.

    Returns (kept_blocks, total_blocks_before, tip_height).
    """
    if keep_blocks < 100:
        raise ValueError("--keep-blocks must be >= 100")

    tmp_db = db_path.with_name("bcp_compact_tmp.db")
    tmp_siblings = [tmp_db, Path(f"{tmp_db}-wal"), Path(f"{tmp_db}-shm")]
    for p in tmp_siblings:
        if p.exists():
            p.unlink()

    swapped = False
    try:
        src = sqlite3.connect(str(db_path), timeout=30)
        schema_rows = src.execute(
            "SELECT type, name, sql FROM sqlite_master "
            "WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        table_names = [name for typ, name, _ in schema_rows if typ == "table"]
        if "blocks" not in table_names:
            src.close()
            raise RuntimeError(f"Table 'blocks' not found in {db_path} (tables: {table_names})")

        max_h = int(src.execute("SELECT COALESCE(MAX(height), 0) FROM blocks").fetchone()[0])
        total_blocks = int(src.execute("SELECT COUNT(*) FROM blocks").fetchone()[0])
        cutoff = max(1, max_h - keep_blocks)
        expected_kept = int(
            src.execute(
                "SELECT COUNT(*) FROM blocks WHERE height <= 1 OR height > ?",
                (cutoff,),
            ).fetchone()[0]
        )
        src_counts: dict[str, int] = {}
        for t in table_names:
            if t != "blocks":
                src_counts[t] = int(
                    src.execute(f'SELECT COUNT(*) FROM "{t.replace(chr(34), chr(34)*2)}"').fetchone()[0]
                )
        src.close()

        dst = sqlite3.connect(str(tmp_db), timeout=30)
        dst.execute("PRAGMA journal_mode=WAL;")
        dst.execute("PRAGMA synchronous=NORMAL;")
        for typ, _, sql in schema_rows:
            if typ == "table":
                dst.execute(sql)
        dst.commit()

        dst.execute(f"ATTACH DATABASE {_sql_quote_path(db_path)} AS olddb;")
        for t in table_names:
            qt = t.replace('"', '""')
            if t == "blocks":
                dst.execute(
                    f'INSERT INTO main."{qt}" SELECT * FROM olddb."{qt}" '
                    "WHERE height <= 1 OR height > ?",
                    (cutoff,),
                )
            else:
                dst.execute(f'INSERT INTO main."{qt}" SELECT * FROM olddb."{qt}"')
        dst.commit()
        dst.execute("DETACH DATABASE olddb;")

        for typ, _, sql in schema_rows:
            if typ != "table":
                dst.execute(sql)
        dst.commit()

        # Verify exact row counts and SQLite integrity before replacing live DB.
        qc = dst.execute("PRAGMA quick_check;").fetchone()[0]
        if qc != "ok":
            dst.close()
            raise RuntimeError(f"PRAGMA quick_check failed on compacted DB: {qc}")

        kept_blocks = int(dst.execute("SELECT COUNT(*) FROM blocks").fetchone()[0])
        if kept_blocks != expected_kept:
            dst.close()
            raise RuntimeError(f"blocks count mismatch: got {kept_blocks}, expected {expected_kept}")

        for t, expected in src_counts.items():
            qt = t.replace('"', '""')
            got = int(dst.execute(f'SELECT COUNT(*) FROM "{qt}"').fetchone()[0])
            if got != expected:
                dst.close()
                raise RuntimeError(f"table {t!r} count mismatch: got {got}, expected {expected}")

        dst.execute("PRAGMA journal_mode=DELETE;")
        dst.commit()
        dst.close()

        st = os.stat(db_path)
        for p in tmp_siblings:
            if p.exists():
                if hasattr(os, "chown"):
                    os.chown(p, st.st_uid, st.st_gid)
                os.chmod(p, st.st_mode & 0o777)

        # Atomically replace db_path WITHOUT unlinking it first so a failed rename
        # never leaves the validator with a missing/empty database. Clean up stale
        # WAL/SHM sidecars only after the rename succeeds.
        os.replace(tmp_db, db_path)
        swapped = True
        for suffix in ("-wal", "-shm"):
            old_sidecar = Path(f"{db_path}{suffix}")
            if old_sidecar.exists():
                old_sidecar.unlink()
        if hasattr(os, "O_DIRECTORY"):
            dir_fd = os.open(str(db_path.parent), os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        return kept_blocks, total_blocks, max_h
    finally:
        if not swapped:
            for p in tmp_siblings:
                if p.exists():
                    try:
                        p.unlink()
                    except OSError:
                        pass


def _wait_for_health(url: str, timeout_s: int = 30) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=3) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(2)
    return False


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Compact a NyxSynth external validator SQLite DB while keeping full state and latest blocks."
    )
    ap.add_argument("--container", default="nyx-ext-validator", help="Docker container name (default: nyx-ext-validator)")
    ap.add_argument("--db-path", default=None, help="Explicit path to bcp.db (auto-detected from container /data mount if omitted)")
    ap.add_argument("--keep-blocks", type=int, default=5000, help="Number of recent blocks to retain alongside genesis (default: 5000)")
    ap.add_argument("--min-gb", type=float, default=8.0, help="Compact only when DB exceeds this size in GiB (default: 8.0)")
    ap.add_argument("--health-url", default="http://127.0.0.1:8100/health", help="Health endpoint to verify after restart (empty string to skip)")
    ap.add_argument("--dry-run", action="store_true", help="Inspect DB size and block range without stopping container or modifying files")
    args = ap.parse_args()

    db_path = _resolve_db_path(args.container, args.db_path)
    if not db_path.exists():
        print(f"SKIP {args.container}: {db_path} not found")
        return 0

    size_bytes = db_path.stat().st_size
    size_gb = size_bytes / (1024 ** 3)
    du0 = shutil.disk_usage(db_path.parent)
    print(
        f"CHECK {args.container}: {db_path} = {size_gb:.2f} GiB "
        f"(threshold {args.min_gb:.2f} GiB, disk used {du0.used/du0.total*100:.1f}%, free {du0.free/(1024**3):.1f} GiB)"
    )

    if args.dry_run:
        src = sqlite3.connect(str(db_path), timeout=15)
        src.execute("PRAGMA query_only=ON;")
        try:
            max_h = int(src.execute("SELECT COALESCE(MAX(height), 0) FROM blocks").fetchone()[0])
            total_blocks = int(src.execute("SELECT COUNT(*) FROM blocks").fetchone()[0])
            cutoff = max(1, max_h - args.keep_blocks)
            keep_n = int(
                src.execute(
                    "SELECT COUNT(*) FROM blocks WHERE height <= 1 OR height > ?",
                    (cutoff,),
                ).fetchone()[0]
            )
            print(f"DRY_RUN: blocks={total_blocks}, tip_height={max_h}, would_keep={keep_n} (cutoff={cutoff})")
        finally:
            src.close()
        return 0

    if size_gb < args.min_gb:
        print(f"SKIP {args.container}: {size_gb:.2f} GiB < threshold {args.min_gb:.2f} GiB")
        return 0

    print(f"=== COMPACTING {args.container} ({size_gb:.2f} GiB) ===")
    subprocess.run(["docker", "stop", args.container], check=True)
    try:
        kept_blocks, total_blocks, max_h = compact_sqlite_db(db_path, args.keep_blocks)
        new_mb = db_path.stat().st_size / (1024 ** 2)
        print(
            f"DONE {args.container}: {size_gb:.2f} GiB -> {new_mb:.1f} MiB "
            f"(kept {kept_blocks}/{total_blocks} blocks, tip_height={max_h})"
        )
    finally:
        subprocess.run(["docker", "start", args.container], check=True)

    if args.health_url:
        ok = _wait_for_health(args.health_url, timeout_s=30)
        print(f"HEALTH {args.health_url}: {'OK' if ok else 'TIMEOUT'}")
        if not ok:
            return 1

    du1 = shutil.disk_usage(db_path.parent)
    print(f"DISK_AFTER: used {du1.used/du1.total*100:.1f}%, free {du1.free/(1024**3):.1f} GiB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
