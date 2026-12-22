---
name: create-csg-pr
description: >-
  Creates a CSG CompactConnect pull request, chooses main or the previous
  stacked branch from the current branch name, and comments @coderabbitai review.
  Use when the user types /create-csg-pr or asks to open a CSG pull request.
---

# Create a CSG pull request

Open a pull request on `csg-org/CompactConnect` with `gh`. After the pull request exists, post `@coderabbitai review` as the authenticated GitHub user.

## Gather branch state

Run these in parallel:

- `git status`
- `git diff` and `git diff --cached`
- `git rev-parse --abbrev-ref HEAD`
- `git log --oneline` for commits that will be in the pull request
- `git remote -v`

Stop if there are uncommitted changes that belong in the pull request. Commit them first.

Stop if the current branch is `main`.

## Choose the base branch

Read the current branch name.

If the name does not contain `stacked`, the base branch is `main`.

If the name contains `stacked`, the pull request targets another stacked branch:

1. Parse the stacked number from the branch name. Match `stacked-` followed by digits, for example `stacked-22` in `dylan/psypact-pipelines-stacked-22-sandbox-tests`.
2. If the number is greater than 1, find the previous stacked branch. Search local branches and `upstream` branches for a name that contains `stacked-<N-1>` and shares the same prefix before `stacked-`. Prefer a branch that is an ancestor of `HEAD`. If more than one match remains, stop and report the candidates.
3. If the number is 1, the base is the branch name with the `-stacked-1...` suffix removed. For `dylan/psypact-pipelines-stacked-1`, the base is `dylan/psypact-pipelines`.
4. If `stacked` is present and no number can be parsed, stop and report the branch name.

Fetch `upstream` before resolving remote branch names:

```bash
git fetch upstream
```

## Push branches

The CSG remote is `upstream` (`https://github.com/csg-org/CompactConnect.git`). Push with `-u` when the branch has no upstream tracking branch.

If the chosen stacked base branch is missing on `upstream`, push that local base branch to `upstream` first. Do not force-push.

Then push the current branch to `upstream`:

```bash
git push -u upstream HEAD
```

## Create the pull request

If an open pull request already exists for this head branch on `csg-org/CompactConnect`, reuse it. Do not open a second pull request.

Otherwise create the pull request against the chosen base:

```bash
gh pr create --repo csg-org/CompactConnect --base "<base-branch>" --head "<current-branch>" --title "the pr title" --body "$(cat <<'EOF'
## Summary
<1-3 bullet points>

## Test plan
[Checklist of TODOs for testing the pull request...]

EOF
)"
```

Draft the title and summary from the full commit range against the base branch, not only the latest commit.

## Request CodeRabbit review

After the pull request is open, post this comment with `gh` so it is authored by the authenticated user:

```bash
gh pr comment <number> --repo csg-org/CompactConnect --body '@coderabbitai review'
```

If that exact comment from the current user is already on the pull request, do not post it again.

## Report

Return the pull request URL, the base branch, and confirmation that the CodeRabbit comment was posted.
