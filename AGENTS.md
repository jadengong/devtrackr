# DevTrackr

## Backend conventions

- Keep HTTP handling in `src/routes`, API contracts in `src/schemas`, and SQLAlchemy models in `src/models`.
- Put business logic and transaction coordination in services. Extract a repository when data access needs to be shared or an ownership rule needs a clear boundary.
- Preserve existing API behavior unless the agreed design changes it.
- Keep the diff focused. Use descriptive branch names without a `codex/` prefix.

## Ship it

Use the design and acceptance criteria agreed in the current chat. “Ship it” authorizes committing, pushing, opening a PR, and requesting a review. “Ship it, including the merge” also authorizes merging and deleting the remote PR branch after post-merge CI passes.

1. Start from current `main` on a new branch. Implement the agreed change. Delegate implementation when pieces have clear, independent boundaries. Use a separate testing subagent when it can verify a concrete failure mode. If delegation is unavailable, run the check yourself and note that in the report.
2. Run relevant local checks. Commit, push, and open a PR ready for review. Include a short diff summary and the checks that actually ran, including any skipped checks.
3. Watch for GitHub Actions and the independent Codex review. If automatic review doesn't start, post `@codex review` once. Address actionable findings and verify review and CI again for the latest PR commit.
4. Merge only with explicit authorization, after review is complete, actionable findings are resolved, and all required checks pass. Otherwise, leave the PR open. Honor GitHub's merge requirements.
5. After merging, verify GitHub Actions on the resulting `main` commit. Once it passes, delete the remote PR branch if it still exists. If post-merge CI fails, keep the branch and report the failing job.

Handle routine fixes within the agreed scope. Ask me if the design needs to change or an action requires my input. If a review, check, or permission blocks progress, report the exact blocker.

Finish with the PR link, diff summary, review outcome, CI results, and merge and branch status.

## Code Review Rules

- Flag changed queries that expose another user's records or leak their existence through counts or summaries.
- For schema changes, look for verification that Alembic can apply the migrations to a fresh PostgreSQL database.
- Flag writes that can report failure after partially committing a change, especially when the write and its activity log entry should succeed together.

### Local branch cleanup

After the PR is merged and CI passes on `main`, clean up the local PR branch in the active checkout. If the working tree is clean, switch to `main`, update it with `git pull --ff-only`, and try `git branch -d <pr-branch>`.

If Git refuses deletion, the branch is checked out in another worktree, or there are local changes, leave the branch in place and report why. Use safe deletion only.

A Codex Cloud chat can clean up its Cloud checkout. Report any remaining cleanup needed in the user's local checkout.