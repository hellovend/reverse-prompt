#!/usr/bin/env bash
# 검사를 통과한 자동 업데이트 PR을 합친다. merge-update 워크플로가 main에서 실행한다.
# PR에 담긴 파일은 읽기만 하고 실행하지 않는다.
# 필요한 환경 변수: REPO, SHA(검사가 돈 커밋), RESULT(검사 결과), RUN_URL, GH_TOKEN
set -euo pipefail

found=$(gh api "repos/$REPO/commits/$SHA/pulls" --jq ".[]
  | select(.state == \"open\" and .head.sha == \"$SHA\" and .base.ref == .base.repo.default_branch)
  | \"\(.number) \(.head.ref)\"")
if [ -z "$found" ]; then
  echo "이 커밋으로 열려 있는 PR이 없다."
  exit 0
fi
read -r number branch <<<"$found"

refuse() {
  gh api "repos/$REPO/issues/$number/comments" -f body="자동으로 합치지 않았습니다.

$1

기록: $RUN_URL" >/dev/null
  echo "$1"
  exit 1
}

[ "$RESULT" = success ] || refuse "검사 워크플로가 통과하지 못했습니다."

# main과 합친 결과를 따로 만들어, main에 있는 검사 코드로 본다
base=$(git rev-parse HEAD)
merged=$(mktemp -d)
git worktree add --quiet --detach "$merged" "$base"
git -C "$merged" -c user.name=check -c user.email=check@localhost \
  merge --quiet --no-edit "$SHA" || refuse "main과 충돌합니다."
problems=$(python3 scripts/check.py --root "$merged" --base "$base" --online 2>&1) || refuse "$problems"

gh api -X PUT "repos/$REPO/pulls/$number/merge" -f sha="$SHA" -f merge_method=squash >/dev/null ||
  refuse "검사는 통과했지만 GitHub가 합치기를 거절했습니다."
gh api -X DELETE "repos/$REPO/git/refs/heads/$branch" >/dev/null || echo "브랜치는 지우지 못했다."
echo "PR #$number 을 합쳤다."
