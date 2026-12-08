#!/bin/sh
# Create a small git repository with a week of commits, for trying weekbrief.
#   sh examples/make_sample_repo.sh /tmp/sample-shop
set -eu
dir=${1:?usage: make_sample_repo.sh <dir>}
rm -rf "$dir"; mkdir -p "$dir"; cd "$dir"
git init -q
git config user.name "Dana Reyes"; git config user.email "dana@example.com"
commit() { # <days ago> <author> <message>
  echo "$3 $(date +%s%N)" >> changes.txt; git add changes.txt
  d=$(date -d "$1 days ago" +%Y-%m-%dT12:00:00)
  GIT_AUTHOR_NAME="$2" GIT_AUTHOR_DATE="$d" GIT_COMMITTER_DATE="$d" git commit -q -m "$3"
}
commit 20 "Dana Reyes" "feat: product list page"
commit 12 "Sam Ortiz" "fix: wrong total when a coupon is removed"
commit 6 "Dana Reyes" "feat: save cart between visits"
commit 5 "Sam Ortiz" "fix: checkout button stuck after a card error"
commit 4 "Dana Reyes" "docs: explain how to run the store locally"
commit 3 "Priya Nair" "feat(search): match on product tags"
commit 2 "Sam Ortiz" "fix: order emails showed the wrong shipping date"
commit 1 "Priya Nair" "test: cover empty-cart checkout"
commit 0 "Dana Reyes" "chore: update dependencies"
echo "created $dir with $(git rev-list --count HEAD) commits"
