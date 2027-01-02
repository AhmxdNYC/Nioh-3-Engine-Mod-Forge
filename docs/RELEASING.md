# Releasing a New Version (Maintainers & Contributors)

Merging a PR into `main` only updates the source code. Players receive an update once a **Release** is built and published.

Any collaborator with **Write** access can publish a release directly from GitHub Actions — no local MSVC, .NET, Zig, or PyInstaller setup is needed.

## 3-Step Release Flow

1. **Bump version & write release notes on `main`** (via PR or direct push):
   - Write `release/notes-vX.Y.Z.md` (follow the format of `release/notes-v3.0.5.md`).
   - Run `py -I tools/fastrel/bump_release.py --version X.Y.Z --notes release/notes-vX.Y.Z.md` (updates `release/VERSION`, runtime manifests, `release/patch_notes.json`, and `mod/tools/menu/patchnotes.dat`).
   - If `launcher/` changed, also update `ForgeAppVersion` in `launcher/forge-core/UpdateCheck.cs` and `FORGE_VERSION` in `launcher/shrine/linux/shrine_report.py`.
   - Ensure `py -I release/check_release.py --source` passes with 0 errors, then merge to `main`.

2. **Run the GitHub Actions Release workflow**:
   - Go to **Actions -> Release (Build & Publish) -> Run workflow** on `main`.
   - Fill in:
     - `version`: e.g. `3.0.6` (must match `release/VERSION` on `main`)
     - `prev_version`: e.g. `3.0.5`
     - `news`: one-line summary starting with `3.0.6: ` (max 240 characters)
     - `reuse_forge`: leave checked unless `launcher/` changed
     - `publish`: leave unchecked for a dry run first, or check to publish live.

3. **What happens automatically**:
   - Builds and tests only the changed modules (reusing GitHub-digest-verified assets from `prev_version` for unchanged modules).
   - Automatically rebuilds `Nioh3Updater.exe` if `install_mod.py` or `updater.py` changed.
   - Stages `Nioh3-Setup.exe`, `Nioh3-Setup-Linux.pyz`, `Nioh3-X.Y.Z-manual-setup.zip`, `Nioh3-X.Y.Z-linux.zip`, and individual mod zips, and runs the launch gate + updater smoke test.
   - Publishes `vX.Y.Z` (Latest), `files-vX.Y.Z`, and `mods-latest` with full SHA-256 digest checks, and records the commit in `release/released_sources.json`.
   - The update site (`nioh3-mod-feedback.vercel.app`) automatically reads GitHub's `Latest` release within ~15 minutes — no site deploy is needed unless a brand-new mod was added or removed (changing the file list in `fallback/stable3.json`).
   - Automated progress embeds (start/plan, build & test results + timings, packaging, and final release link + patch notes) are posted to the contributor Discord channel via the `DISCORD_RELEASE_WEBHOOK` repository secret (never committed to git).
