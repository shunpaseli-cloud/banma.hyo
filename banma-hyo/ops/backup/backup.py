#!/usr/bin/env python3
"""ばん馬表 wipe-prevention backup (store mirror + snapshots + git ops-backup branch).

- Never deletes anything in the source trees.
- Store mirror (latest/) is additive: no --delete equivalent; files removed from the
  source stay in latest/.
- Snapshots: keep the newest 14 files matching YYYYMMDD-HHMM*.tar.gz in snapshots/ only.
- Git: only branch ops-backup, normal push only, never force, never main/gh-pages.
"""
import datetime as dt
import fcntl
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

WS = "/workspace"
STORE = "/cursor/stores/store-b45e78d5-a54d-400b-8865-3b506946b545/banma-backup"
LATEST = os.path.join(STORE, "latest")
SNAPS = os.path.join(STORE, "snapshots")
BACKUP_DIR = "/workspace/banma-hyo/ops/backup"
MANIFEST_DIR = os.path.join(BACKUP_DIR, "manifests")
GIT_DIR = "/workspace/banma-hyo-backup-git"
REPO_URL = "https://github.com/shunpaseli-cloud/banma.hyo.git"
BRANCH = "ops-backup"
KEEP_SNAPSHOTS = 14
MAX_STORE_FILE = 100 * 1024 * 1024
MAX_GIT_FILE = 20 * 1024 * 1024
JST = dt.timezone(dt.timedelta(hours=9))

SOURCES = ["banma-hyo", "banma-v2-rebuild", "banma-moisture-state", "comment_brief"]

# Store exclusions (relative to /workspace/<src>/)
def store_excluded_dir(src, rel):
    parts = rel.split("/")
    if parts[-1] in ("node_modules", ".git"):
        return True
    if src == "banma-hyo" and (rel == "app/frontend/dist" or rel.endswith("/frontend/dist")):
        return True
    return False

PROTECTED = {
    "learned_model.json": "e657cd39",
    "learned_model_y_signals_p9.json": "5194e13b",
    "learned_model_rain.json": "470165d1",
}
PROTECTED_PATHS = [
    "/workspace/banma-hyo/app/frontend/src/data/",
    "/workspace/banma-hyo-recover-main/frontend/src/data/",
]

GIT_TEXT_EXT = {
    ".py", ".sh", ".md", ".txt", ".json", ".csv", ".tsv", ".mjs", ".js", ".cjs", ".jsx",
    ".ts", ".tsx", ".css", ".html", ".yml", ".yaml", ".toml", ".lock", ".cfg", ".ini",
    ".svg", ".xml", ".time", ".sha256", ".log",
}
GIT_TEXT_NAMES = {".gitignore", ".nojekyll", ".env.example", "404.html"}
SECRET_NAME_RE = re.compile(r"(^\.env$|^\.env\.(?!example)|secret|credential|token|\.pem$|\.key$|^id_rsa|^id_ed25519|\.npmrc$|hosts\.yml$)", re.I)
SECRET_CONTENT_RE = re.compile(rb"(ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|ghu_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|BEGIN [A-Z ]*PRIVATE KEY|nfp_[A-Za-z0-9]{20,}|xox[bap]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16})")


def now():
    return dt.datetime.now(JST)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def protected_hashes():
    out = {}
    for base in PROTECTED_PATHS:
        for name, prefix in PROTECTED.items():
            p = base + name
            if os.path.isfile(p):
                h = sha256(p)
                out[p] = {"sha256": h, "expected_prefix": prefix, "ok": h.startswith(prefix)}
            else:
                out[p] = {"sha256": None, "expected_prefix": prefix, "ok": None, "note": "not present"}
    return out


def safe_copystat(src, dst):
    # The store filesystem rejects utime/chmod; content is what matters for a backup.
    try:
        shutil.copystat(src, dst)
    except OSError:
        pass


def same_file(src, dst):
    # mtime cannot be preserved on the store, so compare size + sha256.
    try:
        a, b = os.stat(src), os.stat(dst)
    except FileNotFoundError:
        return False
    if a.st_size != b.st_size:
        return False
    if int(a.st_mtime) == int(b.st_mtime):
        return True
    return sha256(src) == sha256(dst)


def copy_tree(src_name, stats):
    root = os.path.join(WS, src_name)
    if not os.path.isdir(root):
        stats["missing_sources"].append(root)
        return
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        rel_dir = os.path.relpath(dirpath, root)
        rel_dir = "" if rel_dir == "." else rel_dir
        keep = []
        for d in sorted(dirnames):
            rel = f"{rel_dir}/{d}" if rel_dir else d
            full = os.path.join(dirpath, d)
            if os.path.islink(full):
                stats["symlinks"].append({"path": full, "target": os.readlink(full), "kind": "dir", "action": "not copied (store cannot hold symlinks)"})
                continue
            if store_excluded_dir(src_name, rel):
                stats["excluded_dirs"].append(full)
                continue
            if src_name == "banma-v2-rebuild" and rel == "venv":
                # ~16k small files; the store writes ~0.2s per file, so venv is stored as a split tar instead.
                stats["archived_dirs"].append(full)
                continue
            keep.append(d)
        dirnames[:] = keep
        dst_dir = os.path.join(LATEST, src_name, rel_dir) if rel_dir else os.path.join(LATEST, src_name)
        os.makedirs(dst_dir, exist_ok=True)
        for fn in sorted(filenames):
            full = os.path.join(dirpath, fn)
            rel = f"{rel_dir}/{fn}" if rel_dir else fn
            if fn == ".git":
                stats["excluded_dirs"].append(full)
                continue
            if os.path.islink(full):
                tgt = os.readlink(full)
                if os.path.isfile(full):
                    size = os.path.getsize(full)
                    if size > MAX_STORE_FILE:
                        stats["skipped_over_100mb"].append({"path": full, "size": size})
                        continue
                    dst = os.path.join(dst_dir, fn)
                    if not same_file(full, dst):
                        shutil.copyfile(full, dst)
                        safe_copystat(full, dst)
                        stats["copied"] += 1
                    stats["symlinks"].append({"path": full, "target": tgt, "kind": "file", "action": "copied target content"})
                    stats["files"] += 1
                    stats["bytes"] += size
                else:
                    stats["symlinks"].append({"path": full, "target": tgt, "kind": "broken", "action": "recorded only"})
                continue
            if not os.path.isfile(full):
                continue
            size = os.path.getsize(full)
            if size > MAX_STORE_FILE:
                stats["skipped_over_100mb"].append({"path": full, "size": size})
                continue
            dst = os.path.join(dst_dir, fn)
            try:
                if not same_file(full, dst):
                    tmp = dst + ".bkpart"
                    shutil.copyfile(full, tmp)
                    safe_copystat(full, tmp)
                    os.replace(tmp, dst)
                    stats["copied"] += 1
            except OSError as e:
                stats["errors"].append({"path": full, "error": str(e)})
                continue
            stats["files"] += 1
            stats["bytes"] += size


PART_SIZE = 95 * 1024 * 1024  # the store rejects files over 100MB
SNAP_RE = re.compile(r"^(\d{8}-\d{4}(?:-\d{2})?)\.tar\.gz(\.part\d{2})?$")


def archive_venv():
    """Store banma-v2-rebuild/venv as split tar.gz parts (<95MB each) under latest/banma-v2-rebuild/_venv_archive/.
    Files over 100MB are skipped and listed. Symlinks are kept inside the tar."""
    src = "/workspace/banma-v2-rebuild/venv"
    if not os.path.isdir(src):
        return None
    outdir = os.path.join(LATEST, "banma-v2-rebuild", "_venv_archive")
    os.makedirs(outdir, exist_ok=True)
    skipped = []
    def filt(ti):
        full = os.path.join("/workspace/banma-v2-rebuild", ti.name)
        if ti.isfile() and not os.path.islink(full) and ti.size > MAX_STORE_FILE:
            skipped.append({"path": full, "size": ti.size})
            return None
        return ti
    fd, tmp = tempfile.mkstemp(prefix="banma-venv-", suffix=".tar.gz", dir=BACKUP_DIR)
    os.close(fd)
    try:
        with tarfile.open(tmp, "w:gz") as tf:
            tf.add(src, arcname="venv", filter=filt)
        digest = sha256(tmp)
        size = os.path.getsize(tmp)
        marker = os.path.join(outdir, "venv.sha256")
        prev = open(marker).read().split()[0] if os.path.exists(marker) else None
        parts = []
        if prev == digest and any(f.startswith("venv.tar.gz") for f in os.listdir(outdir)):
            parts = sorted(os.path.join(outdir, f) for f in os.listdir(outdir) if f.startswith("venv.tar.gz"))
            changed = False
        else:
            changed = True
            with open(tmp, "rb") as f:
                k = 0
                while True:
                    chunk = f.read(PART_SIZE)
                    if not chunk:
                        break
                    name = "venv.tar.gz" if size <= PART_SIZE else f"venv.tar.gz.part{k:02d}"
                    path = os.path.join(outdir, name)
                    with open(path, "wb") as o:
                        o.write(chunk)
                    parts.append(path)
                    k += 1
            with open(marker, "w") as m:
                m.write(f"{digest}  venv.tar.gz\n")
    finally:
        os.remove(tmp)
    return {"source": src, "parts": parts, "bytes": size, "sha256": digest, "rewritten": changed,
            "skipped_over_100mb": skipped,
            "restore": "cat " + outdir + "/venv.tar.gz.part* > venv.tar.gz && tar -xzf venv.tar.gz -C /workspace/banma-v2-rebuild"}


def make_snapshot(stamp):
    """Snapshot of latest/. If the archive exceeds the store's 100MB per-file limit,
    it is split into <name>.tar.gz.partNN pieces (rejoin with cat)."""
    os.makedirs(SNAPS, exist_ok=True)
    name = stamp
    i = 1
    def taken(n):
        return any(f == n + ".tar.gz" or f.startswith(n + ".tar.gz.part") for f in os.listdir(SNAPS))
    while taken(name):  # never overwrite an existing snapshot
        name = f"{stamp}-{i:02d}"
        i += 1
    fd, tmp = tempfile.mkstemp(prefix="banma-snap-", suffix=".tar.gz", dir=BACKUP_DIR)
    os.close(fd)
    written = []
    try:
        with tarfile.open(tmp, "w:gz") as tf:
            tf.add(LATEST, arcname="latest")
        size = os.path.getsize(tmp)
        if size <= PART_SIZE:
            path = os.path.join(SNAPS, name + ".tar.gz")
            shutil.copyfile(tmp, path)
            written.append(path)
        else:
            with open(tmp, "rb") as f:
                k = 0
                while True:
                    chunk = f.read(PART_SIZE)
                    if not chunk:
                        break
                    path = os.path.join(SNAPS, f"{name}.tar.gz.part{k:02d}")
                    with open(path, "wb") as out:
                        out.write(chunk)
                    written.append(path)
                    k += 1
    finally:
        os.remove(tmp)
    # retention: keep newest KEEP_SNAPSHOTS snapshot sets; delete only our own snapshot names, only inside snapshots/
    groups = {}
    for f in os.listdir(SNAPS):
        m = SNAP_RE.match(f)
        if m:
            groups.setdefault(m.group(1), []).append(f)
    keys = sorted(groups)
    removed = []
    for g in keys[:-KEEP_SNAPSHOTS] if len(keys) > KEEP_SNAPSHOTS else []:
        for f in groups[g]:
            os.remove(os.path.join(SNAPS, f))
            removed.append(f)
    kept = min(len(keys), KEEP_SNAPSHOTS)
    return {"name": name, "parts": written, "bytes": size, "split": len(written) > 1}, removed, kept


def run(cmd, cwd=None, check=False):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} -> {p.returncode}: {p.stderr.strip()[:500]}")
    return p


def git_eligible(src, rel, full, stats):
    parts = rel.split("/")
    if any(p in ("node_modules", ".git", "venv", "dist", "__pycache__", ".venv") for p in parts):
        return False
    fn = parts[-1]
    if SECRET_NAME_RE.search(fn):
        stats["git_skipped_secret_name"].append(full)
        return False
    ext = os.path.splitext(fn)[1].lower()
    if ext not in GIT_TEXT_EXT and fn not in GIT_TEXT_NAMES:
        return False
    size = os.path.getsize(full)
    if size >= MAX_GIT_FILE:
        stats["git_skipped_over_20mb"].append({"path": full, "size": size})
        return False
    # outputs: under ops/ and validations/ only text outputs; code anywhere is fine.
    if src == "banma-hyo" and (rel.startswith("ops/") or rel.startswith("validations/")):
        if ext not in {".py", ".sh", ".md", ".txt", ".json", ".csv", ".tsv", ".mjs", ".js", ".log", ".time", ".sha256", ".html"}:
            return False
    try:
        with open(full, "rb") as f:
            head = f.read(8192)
        if b"\x00" in head:
            return False
        if size < 5 * 1024 * 1024:
            with open(full, "rb") as f:
                if SECRET_CONTENT_RE.search(f.read()):
                    stats["git_skipped_secret_content"].append(full)
                    return False
    except OSError:
        return False
    return True


def git_backup(stamp):
    res = {"status": "skipped", "branch": BRANCH, "reason": None}
    auth = run(["gh", "auth", "status"])
    if auth.returncode != 0:
        res["reason"] = "gh auth status failed"
        return res
    ls = run(["git", "ls-remote", "--heads", REPO_URL, BRANCH])
    if ls.returncode != 0:
        res["reason"] = "git ls-remote failed: " + ls.stderr.strip()[:300]
        return res
    remote_exists = bool(ls.stdout.strip())
    if not os.path.isdir(os.path.join(GIT_DIR, ".git")):
        if os.path.exists(GIT_DIR) and os.listdir(GIT_DIR):
            res["reason"] = f"{GIT_DIR} exists and is not a git clone; left untouched"
            return res
        run(["git", "clone", "--no-checkout", REPO_URL, GIT_DIR], check=True)
        run(["git", "-C", GIT_DIR, "config", "user.name", "banma-backup"])
        run(["git", "-C", GIT_DIR, "config", "user.email", "banma-backup@localhost"])
    # safety: the backup clone must never have main/gh-pages as push target
    if remote_exists:
        run(["git", "-C", GIT_DIR, "fetch", "origin", f"+refs/heads/{BRANCH}:refs/remotes/origin/{BRANCH}"], check=True)
        cur = run(["git", "-C", GIT_DIR, "symbolic-ref", "--short", "-q", "HEAD"]).stdout.strip()
        if cur != BRANCH:
            has_local = run(["git", "-C", GIT_DIR, "rev-parse", "-q", "--verify", f"refs/heads/{BRANCH}"]).returncode == 0
            if has_local:
                run(["git", "-C", GIT_DIR, "checkout", BRANCH], check=True)
            else:
                run(["git", "-C", GIT_DIR, "checkout", "-b", BRANCH, f"origin/{BRANCH}"], check=True)
        else:
            run(["git", "-C", GIT_DIR, "merge", "--ff-only", f"origin/{BRANCH}"], check=True)
    else:
        cur = run(["git", "-C", GIT_DIR, "symbolic-ref", "--short", "-q", "HEAD"]).stdout.strip()
        if cur != BRANCH:
            run(["git", "-C", GIT_DIR, "checkout", "--orphan", BRANCH], check=True)
            run(["git", "-C", GIT_DIR, "rm", "-rf", "-q", "--cached", "."])
            # remove checked-out main files from the backup clone's own worktree only
            for entry in os.listdir(GIT_DIR):
                if entry == ".git":
                    continue
                p = os.path.join(GIT_DIR, entry)
                if os.path.isdir(p) and not os.path.islink(p):
                    shutil.rmtree(p)
                else:
                    os.remove(p)
    stats = {"git_skipped_secret_name": [], "git_skipped_secret_content": [], "git_skipped_over_20mb": [], "git_files": 0, "git_bytes": 0}
    for src in SOURCES:
        root = os.path.join(WS, src)
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            rel_dir = os.path.relpath(dirpath, root)
            rel_dir = "" if rel_dir == "." else rel_dir
            dirnames[:] = [d for d in dirnames if d not in ("node_modules", ".git", "venv", "dist", "__pycache__", ".venv") and not os.path.islink(os.path.join(dirpath, d))]
            for fn in filenames:
                full = os.path.join(dirpath, fn)
                rel = f"{rel_dir}/{fn}" if rel_dir else fn
                if os.path.islink(full) or not os.path.isfile(full):
                    continue
                if not git_eligible(src, rel, full, stats):
                    continue
                dst = os.path.join(GIT_DIR, src, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                if not same_file(full, dst):
                    shutil.copyfile(full, dst)
                stats["git_files"] += 1
                stats["git_bytes"] += os.path.getsize(full)
    readme = os.path.join(GIT_DIR, "BACKUP_README.md")
    with open(readme, "w") as f:
        f.write("# ops-backup\n\nばん馬表の作業消失対策バックアップ（コード＋小さいテキスト出力）。\n"
                "対象: /workspace/banma-hyo, /workspace/banma-v2-rebuild, /workspace/banma-moisture-state, /workspace/comment_brief\n"
                "除外: node_modules, dist, venv, .git, 20MB以上のファイル, バイナリ, 秘密情報らしきファイル。\n"
                "全量（バイナリ含む）はボット保存場所の banma-backup/ を参照。復元手順: /workspace/banma-hyo/ops/backup/restore.md\n"
                "このブランチは main / gh-pages とは無関係。\n")
    run(["git", "-C", GIT_DIR, "add", "-A", "--", "."], check=True)
    # guard: staged paths must be under our dirs
    staged = run(["git", "-C", GIT_DIR, "ls-files"]).stdout.split("\n")
    bad = [s for s in staged if s and not (s == "BACKUP_README.md" or s.split("/")[0] in SOURCES)]
    if bad:
        res["reason"] = "unexpected tracked paths in backup clone: " + ", ".join(bad[:5])
        return res
    changed = run(["git", "-C", GIT_DIR, "diff", "--cached", "--quiet"]).returncode != 0
    if changed:
        run(["git", "-C", GIT_DIR, "commit", "-q", "-m", f"ops backup {stamp} JST"], check=True)
    head = run(["git", "-C", GIT_DIR, "rev-parse", "HEAD"]).stdout.strip()
    push = run(["git", "-C", GIT_DIR, "push", "origin", f"refs/heads/{BRANCH}:refs/heads/{BRANCH}"])
    remote_after = run(["git", "ls-remote", "--heads", REPO_URL, BRANCH]).stdout.split()
    res.update({
        "committed": changed,
        "head": head,
        "remote_head": remote_after[0] if remote_after else None,
        "push_rc": push.returncode,
        "push_output": (push.stdout + push.stderr).strip()[-600:],
        "files": stats["git_files"],
        "bytes": stats["git_bytes"],
        "skipped_over_20mb": stats["git_skipped_over_20mb"],
        "skipped_secret_name": stats["git_skipped_secret_name"],
        "skipped_secret_content": stats["git_skipped_secret_content"],
        "branch_url": f"https://github.com/shunpaseli-cloud/banma.hyo/tree/{BRANCH}",
    })
    res["status"] = "pushed" if push.returncode == 0 and res["remote_head"] == head else "push_failed"
    return res


def main():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    lockf = open(os.path.join(BACKUP_DIR, ".backup.lock"), "w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print(json.dumps({"status": "locked", "reason": "another backup is running"}))
        return 4
    t0 = now()
    stamp = t0.strftime("%Y%m%d-%H%M")
    before = protected_hashes()
    os.makedirs(LATEST, exist_ok=True)
    stats = {"files": 0, "bytes": 0, "copied": 0, "skipped_over_100mb": [], "symlinks": [], "excluded_dirs": [], "errors": [], "missing_sources": [], "archived_dirs": []}
    for s in SOURCES:
        copy_tree(s, stats)
    venv_info = archive_venv()
    if venv_info:
        stats["skipped_over_100mb"].extend(venv_info["skipped_over_100mb"])
    snap_info, removed, snap_count = make_snapshot(stamp)
    try:
        git_res = git_backup(stamp)
    except Exception as e:  # git failure must not break the store backup
        git_res = {"status": "error", "reason": str(e)[:500]}
    after = protected_hashes()
    manifest = {
        "created_jst": t0.isoformat(timespec="seconds"),
        "finished_jst": now().isoformat(timespec="seconds"),
        "sources": [os.path.join(WS, s) for s in SOURCES],
        "latest_dir": LATEST,
        "file_count": stats["files"],
        "total_bytes": stats["bytes"],
        "copied_this_run": stats["copied"],
        "skipped_over_100mb": stats["skipped_over_100mb"],
        "symlinks": stats["symlinks"],
        "excluded_dirs": stats["excluded_dirs"],
        "missing_sources": stats["missing_sources"],
        "errors": stats["errors"],
        "venv_archive": venv_info,
        "archived_dirs": stats["archived_dirs"],
        "snapshot": snap_info,
        "snapshots_pruned": removed,
        "snapshot_count": snap_count,
        "protected_before": before,
        "protected_after": after,
        "protected_unchanged": before == after,
        "git": git_res,
    }
    os.makedirs(MANIFEST_DIR, exist_ok=True)
    mname = f"manifest-{t0.strftime('%Y%m%d-%H%M%S')}.json"
    mpath = os.path.join(MANIFEST_DIR, mname)
    with open(mpath, "w") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    shutil.copyfile(mpath, os.path.join(STORE, "manifest-" + mname[9:]))
    shutil.copyfile(mpath, os.path.join(LATEST, "MANIFEST.json")) if not os.path.exists(os.path.join(LATEST, "MANIFEST.json")) else shutil.copyfile(mpath, os.path.join(LATEST, "MANIFEST.json"))
    prot_ok = all(v["ok"] in (True, None) for v in after.values()) and before == after
    summary = {
        "status": "ok" if not stats["errors"] and prot_ok else "warn",
        "time_jst": t0.strftime("%Y-%m-%d %H:%M"),
        "files": stats["files"],
        "bytes": stats["bytes"],
        "copied": stats["copied"],
        "skipped_over_100mb": len(stats["skipped_over_100mb"]),
        "snapshot": snap_info["parts"],
        "snapshots": snap_count,
        "protected_ok": prot_ok,
        "git": git_res.get("status"),
        "git_head": git_res.get("remote_head"),
        "manifest": mpath,
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
