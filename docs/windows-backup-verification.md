# Verify backups on GitHub Actions

The Windows backup workflow checks Foliotrace’s CLI and native file publication
on GitHub’s standard `windows-latest` runner. The verified run used **Windows
Server 2025**. The runner label can move to a newer image, so check **Set up
job** in the logs when recording a new result.

The workflow lives on `verify/windows-backup-5a174c9`. It runs when that branch
is pushed. The tests generate a small PDF and EPUB and populate a temporary
SQLite library with highlights, notes, saved answers, and reading positions.
The workflow uploads no artifacts. [Workflow at the verified commit](https://github.com/costinEEST/foliotrace/blob/ab9ee6f9928522d256020b5b943e2077aad82789ec94501e99dde5bc9dfd5fae/.github/workflows/windows-backup-verification.yml)

## Rerun the verified commit

With GitHub CLI access to the repository, rerun the existing workflow and
watch for its exit status:

```sh
gh run rerun 48340995997 -R costinEEST/foliotrace
gh run watch 48340995997 -R costinEEST/foliotrace --exit-status
gh run view 48340995997 -R costinEEST/foliotrace --log
```

The verified run checked out `ab9ee6f`, which includes the backup CLI from
`5a174c9`. All 18 backup tests passed. [GitHub Actions run](https://github.com/costinEEST/foliotrace/actions/runs/48340995997)

## Run the workflow for changes

1. Work on the verification branch and commit the changes there. For another
   test branch, update `on.push.branches` in the workflow to match its name.
2. Push that branch. For the existing verification branch, use:

   ```sh
   git push origin HEAD:refs/heads/verify/windows-backup-5a174c9
   gh run list -R costinEEST/foliotrace --branch verify/windows-backup-5a174c9 --limit 5
   ```

3. Use the run ID for the commit you pushed. Check the runner image, commit,
   and test summary in the log:

   ```sh
   gh run watch RUN_ID -R costinEEST/foliotrace --exit-status
   gh run view RUN_ID -R costinEEST/foliotrace --log
   ```

## What the job does

1. Initializes the repository with `git init --object-format=sha256`. It
   fetches `GITHUB_REF`, checks that `FETCH_HEAD` equals `GITHUB_SHA`, and
   checks out that commit. The first run used `actions/checkout@v4` and failed
   to fetch the repository’s SHA-256 commit. The explicit checkout succeeded.
2. Installs the Python version in `.python-version` with
   `actions/setup-python@v6`, installs uv, and runs `uv sync --locked`.
3. Runs the backup suite:

   ```powershell
   uv run --locked python -m unittest -v tests.test_backup
   ```

The suite covers a `create → verify → restore` round trip with spaces and
Unicode in paths, byte-identical book files, and preserved library data. It
also checks that an existing archive and directories that appear during
restore are preserved, and that failures clean up partial files.
