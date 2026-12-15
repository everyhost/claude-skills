#!/bin/bash
# backup.sh - back up a site exactly as it is now, before anything changes.
#
#   backup.sh --url https://example.co.uk --to site-refine/backup/2026-12-14 \
#             [--project /path/to/site/code] [--server myserver:/var/www/example/]
#
# What it saves (only reads from the site, project and server; never changes or deletes them):
#   public/   a slow mirror of the public site with wget (pages, images, CSS, JS)
#   project/  the site's code as it is now, uncommitted changes included (no node_modules)
#             plus git-state.txt (commit, branch, uncommitted files) if it is a git repo
#   server/   a copy pulled from the server with rsync (pull only, never push)
# Then writes MANIFEST.sha256 and checks every file against it.
set -u
URL="" ; TO="" ; PROJECT="" ; SERVER=""
while [ $# -gt 0 ]; do
  case "$1" in
    --url) URL="$2"; shift 2 ;;
    --to) TO="$2"; shift 2 ;;
    --project) PROJECT="$2"; shift 2 ;;
    --server) SERVER="$2"; shift 2 ;;
    *) echo "unknown option $1"; exit 2 ;;
  esac
done
[ -z "$URL" ] || [ -z "$TO" ] && { echo "usage: backup.sh --url URL --to DIR [--project DIR] [--server host:/path/]"; exit 2; }
if [ -e "$TO" ] && [ -n "$(ls -A "$TO" 2>/dev/null)" ]; then
  echo "$TO already has files in it. Pick a new folder (backups are never overwritten)."; exit 2
fi
mkdir -p "$TO"
HOST=$(printf '%s' "$URL" | sed -E 's#^https?://##; s#/.*##')
echo "Backing up $URL to $TO"
{
  echo "site: $URL"
  echo "taken: $(date '+%Y-%m-%d %H:%M:%S %Z')"
} > "$TO/README.txt"

# 1. public mirror (slow: one request a second, respects robots.txt, stays on this host)
if command -v wget >/dev/null; then
  echo "- mirroring the public site (slowly, this can take a few minutes)"
  wget --mirror --page-requisites --adjust-extension --no-parent --wait=1 --random-wait \
       --level="${MIRROR_LEVEL:-6}" --quota=500m --timeout=30 --tries=2 -e robots=on \
       --domains="$HOST,www.$HOST" --user-agent="Mozilla/5.0 (compatible; site-refine/1.0)" \
       --directory-prefix="$TO/public" --no-verbose "$URL/" 2> "$TO/public-wget.log"
  echo "  $(find "$TO/public" -type f 2>/dev/null | wc -l | tr -d ' ') files mirrored (log: public-wget.log)"
  echo "public mirror: public/" >> "$TO/README.txt"
else
  echo "- wget not installed: skipping the public mirror (snapshot.py --save-html keeps the raw pages)"
fi

# 2. project code as it is right now
if [ -n "$PROJECT" ]; then
  if [ -d "$PROJECT" ]; then
    echo "- copying the project folder (without node_modules and build caches)"
    mkdir -p "$TO/project"
    rsync -a --exclude node_modules --exclude .next --exclude .cache --exclude site-refine \
          "$PROJECT"/ "$TO/project/"
    if git -C "$PROJECT" rev-parse --git-dir >/dev/null 2>&1; then
      {
        echo "commit: $(git -C "$PROJECT" rev-parse HEAD)"
        echo "branch: $(git -C "$PROJECT" rev-parse --abbrev-ref HEAD)"
        echo "uncommitted files:"; git -C "$PROJECT" status --porcelain
      } > "$TO/project-git-state.txt"
      echo "  git state saved (project-git-state.txt)"
    fi
    echo "project copy: project/" >> "$TO/README.txt"
  else
    echo "- project folder $PROJECT not found: skipped"
  fi
fi

# 3. server copy (pull only)
if [ -n "$SERVER" ]; then
  echo "- pulling a copy from $SERVER (read-only on the server)"
  mkdir -p "$TO/server"
  if rsync -a --exclude node_modules "$SERVER" "$TO/server/" 2> "$TO/server-rsync.log"; then
    echo "  $(find "$TO/server" -type f | wc -l | tr -d ' ') files pulled"
    echo "server copy: server/ (from $SERVER)" >> "$TO/README.txt"
  else
    echo "  rsync failed (see server-rsync.log); the public mirror is still there"
  fi
fi

# 4. manifest and check
( cd "$TO" && find . -type f ! -name MANIFEST.sha256 ! -name BACKUP-OK.txt -print0 | sort -z | xargs -0 shasum -a 256 > MANIFEST.sha256 )
COUNT=$(wc -l < "$TO/MANIFEST.sha256" | tr -d ' ')
if ( cd "$TO" && shasum -a 256 -c MANIFEST.sha256 >/dev/null 2>&1 ); then
  SIZE=$(du -sh "$TO" | cut -f1)
  echo "Backup OK: $COUNT files, $SIZE, every file matches MANIFEST.sha256"
  echo "Backup OK: $COUNT files, $SIZE, checked $(date '+%Y-%m-%d %H:%M')" > "$TO/BACKUP-OK.txt"
  exit 0
else
  echo "Backup check FAILED: some files do not match MANIFEST.sha256"
  exit 1
fi
