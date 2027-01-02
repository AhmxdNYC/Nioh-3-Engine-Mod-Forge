r"""discord_hook.py - Automated, zero-AI Discord webhook reporting for the release pipeline.

Reads the webhook URL from --discord-webhook or the DISCORD_RELEASE_WEBHOOK env var.
Never hardcoded in source; silently no-ops when unset; network errors warn and never fail a release.

  py -I tools\fastrel\discord_hook.py --mock   (sends a realistic preview sequence to DISCORD_RELEASE_WEBHOOK)
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
from pathlib import Path
import time
import urllib.error
import urllib.request

PUBLIC_REPO = "AhmxdNYC/Nioh-3-Engine-Mod-Forge"
SITE_URL = "https://nioh3-mod-feedback.vercel.app"
USERNAME = "Nioh 3 Release Bot"

COLOR_BLUE = 0x5865F2    # started / dry-run
COLOR_GREEN = 0x57F287   # passed / packaged
COLOR_GOLD = 0xF5B942    # live release
COLOR_RED = 0xED4245     # failed


def _iso_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _fmt_dur(secs: float) -> str:
    s = max(0, int(round(secs)))
    m, r = divmod(s, 60)
    return f"{m}m {r:02d}s" if m else f"{r}s"


def _fmt_min(mins: float) -> str:
    return _fmt_dur(mins * 60.0)


def _trim(text: str, limit: int) -> str:
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 4)].rstrip() + "\n..."


def _run_url() -> str:
    srv = os.environ.get("GITHUB_SERVER_URL", "")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    rid = os.environ.get("GITHUB_RUN_ID", "")
    return f"{srv}/{repo}/actions/runs/{rid}" if srv and repo and rid else ""


def _actor(override: str = "") -> str:
    """Display name for Discord: explicit nickname -> RELEASE_ACTOR -> GITHUB_ACTOR -> 'maintainer' (never leaks local OS username)."""
    return (override or os.environ.get("RELEASE_ACTOR") or os.environ.get("GITHUB_ACTOR") or "maintainer").strip()


class DiscordNotifier:
    def __init__(self, url: str | None = None, actor: str = ""):
        self.url = (url or os.environ.get("DISCORD_RELEASE_WEBHOOK") or "").strip()
        self.actor = _actor(actor)

    @property
    def enabled(self) -> bool:
        return bool(self.url)

    def send_embed(self, title: str, color: int, description: str = "", fields: list[dict] | None = None,
                   url: str = "", footer: str = "") -> bool:
        if not self.url:
            return False
        embed: dict = {
            "title": _trim(title, 250),
            "color": color,
            "timestamp": _iso_now(),
        }
        if description:
            embed["description"] = _trim(description, 4000)
        if url:
            embed["url"] = url
        if fields:
            embed["fields"] = [
                {
                    "name": _trim(str(f["name"]), 250),
                    "value": _trim(str(f["value"]) or "-", 1020),
                    "inline": bool(f.get("inline", False)),
                }
                for f in fields[:25]
            ]
        if footer:
            embed["footer"] = {"text": _trim(footer, 200)}
        payload = json.dumps({"username": USERNAME, "embeds": [embed]}).encode("utf-8")
        req = urllib.request.Request(
            self.url,
            data=payload,
            headers={"Content-Type": "application/json", "User-Agent": "Nioh3-ReleaseBot/1.0"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return 200 <= r.status < 300
        except (urllib.error.URLError, OSError) as err:
            print(f"[discord_hook] warn: webhook post failed: {err}", flush=True)
            return False

    def send_text(self, content: str) -> bool:
        """Send plain copy-pasteable Discord markdown message(s) (chunked at 1950 chars)."""
        if not self.url:
            return False
        text = (content or "").strip()
        if not text:
            return False
        chunks, cur = [], ""
        for line in text.splitlines(keepends=True):
            if len(cur) + len(line) > 1950 and cur:
                chunks.append(cur.rstrip())
                cur = line
            else:
                cur += line
        if cur.strip():
            chunks.append(cur.rstrip())
        ok = True
        for i, chunk in enumerate(chunks):
            if i:
                time.sleep(0.5)
            payload = json.dumps({"username": USERNAME, "content": chunk}).encode("utf-8")
            req = urllib.request.Request(
                self.url,
                data=payload,
                headers={"Content-Type": "application/json", "User-Agent": "Nioh3-ReleaseBot/1.0"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=15) as r:
                    ok = ok and (200 <= r.status < 300)
            except (urllib.error.URLError, OSError) as err:
                print(f"[discord_hook] warn: webhook text post failed: {err}", flush=True)
                ok = False
        return ok

    def notify_start(self, version: str, prev_version: str, publish: bool, info: dict, jobs: list,
                     reuse_forge: bool, updater_rebuilt: bool) -> bool:
        mode = "LIVE PUBLISH" if publish else "DRY RUN"
        affected = sorted(info.get("affected") or [])
        builds = [j for j in jobs if getattr(j, "kind", "") == "build" or getattr(j, "id", "") == "forge:build-verify"]
        tests = [j for j in jobs if j not in builds]
        scope = f"Full Suite ({info['full_why']})" if info.get("full_why") else "Targeted (changed mods only)"
        rebuilding = ", ".join(f"`{m}`" for m in affected[:20]) if affected else "_none (metadata only)_"
        if len(affected) > 20:
            rebuilding += f" (+{len(affected) - 20} more)"
        test_preview = ", ".join(f"`{j.id}`" for j in tests[:10]) if tests else "_none_"
        if len(tests) > 10:
            test_preview += f" (+{len(tests) - 10} more)"

        fields = [
            {"name": "Version", "value": f"`v{prev_version}` -> `v{version}`", "inline": True},
            {"name": "Mode", "value": f"**{mode}**", "inline": True},
            {"name": "Triggered By", "value": f"`{self.actor}`", "inline": True},
            {"name": "Pipeline Scope", "value": scope, "inline": False},
            {"name": f"Rebuilding ({len(affected)} module(s))", "value": rebuilding, "inline": False},
            {"name": "Mod Forge", "value": "Reused" if reuse_forge else "Rebuilding (Win + Linux)", "inline": True},
            {"name": "Updater", "value": "Rebuilt" if updater_rebuilt else "Reused", "inline": True},
            {"name": "Jobs Planned", "value": f"**{len(jobs)}** total (`{len(builds)}` builds, `{len(tests)}` tests)", "inline": True},
            {"name": "Expected Tests", "value": test_preview, "inline": False},
        ]
        run_url = _run_url()
        if run_url:
            fields.append({"name": "Actions Run", "value": f"[View Live Logs]({run_url})", "inline": False})
        return self.send_embed(
            title=f"🚀 Release v{version} Started ({mode})",
            color=COLOR_BLUE,
            description=f"Building and verifying **Nioh 3 Engine Mod Forge `v{version}`** against `v{prev_version}`.",
            fields=fields,
            url=run_url,
            footer=f"{PUBLIC_REPO} • Automated Release Pipeline",
        )

    def notify_tests(self, version: str, jobs: list, duration_s: float) -> bool:
        passed = [j for j in jobs if j.status in ("PASS", "XPASS")]
        failed = [j for j in jobs if j.status in ("FAIL", "TIMEOUT", "BLOCKED")]
        skipped = [j for j in jobs if j.status not in ("PASS", "XPASS", "FAIL", "TIMEOUT", "BLOCKED")]
        ok = not failed

        slowest = sorted(jobs, key=lambda j: getattr(j, "secs", 0), reverse=True)[:6]
        slow_lines = "\n".join(f"{j.status:<7} {_fmt_dur(j.secs):>7}  {j.id}" for j in slowest) or "(none)"

        fields = [
            {"name": "Passed", "value": f"✅ **{len(passed)}**", "inline": True},
            {"name": "Failed", "value": f"❌ **{len(failed)}**", "inline": True},
            {"name": "Skipped", "value": f"⏭️ **{len(skipped)}**", "inline": True},
            {"name": "Build + Test Time", "value": f"⏱️ `{_fmt_dur(duration_s)}`", "inline": True},
            {"name": "Slowest Jobs", "value": f"```\n{slow_lines}\n```", "inline": False},
        ]
        if failed:
            fail_lines = "\n".join(
                f"- `{j.id}` ({j.status}, {_fmt_dur(j.secs)}){': ' + j.why if getattr(j, 'why', '') else ''}"
                for j in failed[:12]
            )
            if len(failed) > 12:
                fail_lines += f"\n... and {len(failed) - 12} more"
            fields.append({"name": "Failed Jobs (Publish Blocked)", "value": fail_lines, "inline": False})

        return self.send_embed(
            title=f"{'✅' if ok else '❌'} v{version} Build & Tests {'Passed' if ok else 'Failed'}",
            color=COLOR_GREEN if ok else COLOR_RED,
            fields=fields,
            url=_run_url(),
            footer=f"{PUBLIC_REPO} • {len(passed)}/{len(jobs)} passed",
        )

    def notify_packaged(self, version: str, duration_s: float, report: dict | None = None) -> bool:
        desc = f"All release zips, installers, and SHA-256 manifests staged in `{_fmt_dur(duration_s)}`."
        fields = [{"name": "Package Time", "value": f"⏱️ `{_fmt_dur(duration_s)}`", "inline": True}]
        if isinstance(report, dict):
            if "assets" in report:
                fields.append({"name": "Assets Staged", "value": f"`{report['assets']}`", "inline": True})
            if "reused" in report:
                fields.append({"name": "Reused (Verified)", "value": f"`{report['reused']}`", "inline": True})
        return self.send_embed(
            title=f"📦 v{version} Packaged & Audited",
            color=COLOR_GREEN,
            description=desc,
            fields=fields,
            url=_run_url(),
            footer=f"{PUBLIC_REPO} • Proceeding to Publish & Smoke Test",
        )

    def notify_done(self, version: str, publish: bool, rc: int, stages: list[dict], total_min: float,
                    notes_path: Path | None = None, news: str = "", error: str = "") -> bool:
        rel_url = f"https://github.com/{PUBLIC_REPO}/releases/tag/v{version}"
        ok = rc == 0
        if ok and publish:
            title = f"🎉 Nioh 3 Engine Mod Forge v{version} is LIVE!"
            color = COLOR_GOLD
        elif ok:
            title = f"✅ v{version} Dry Run Passed (Not Published)"
            color = COLOR_BLUE
        else:
            title = f"❌ v{version} Release Failed (exit {rc})"
            color = COLOR_RED

        timing_lines = [f"{r['stage']:<36} {_fmt_min(r['dur']):>8}" for r in stages]
        timing_lines.append("-" * 45)
        timing_lines.append(f"{'TOTAL':<36} {_fmt_min(total_min):>8}")

        fields = []
        if error:
            fields.append({"name": "Failure Reason", "value": f"```\n{_trim(error, 950)}\n```", "inline": False})
        fields.append({"name": "Stage Timings", "value": "```\n" + "\n".join(timing_lines) + "\n```", "inline": False})

        links = []
        if ok and publish:
            links.append(f"• [GitHub Release v{version}]({rel_url})")
            links.append(f"• [Updater Feed & Site]({SITE_URL})")
        run_url = _run_url()
        if run_url:
            links.append(f"• [GitHub Actions Run]({run_url})")
        if links:
            fields.append({"name": "Links", "value": "\n".join(links), "inline": False})

        sent = self.send_embed(
            title=title,
            color=color,
            description=news if ok else "Release halted before going live. Check the failed stage above.",
            fields=fields,
            url=rel_url if (ok and publish) else run_url,
            footer=f"{PUBLIC_REPO} • Total time: {_fmt_min(total_min)}",
        )
        if ok and notes_path and notes_path.is_file():
            time.sleep(0.8)
            notes_txt = notes_path.read_text(encoding="utf-8", errors="replace").strip()
            msg = f"{notes_txt}\n\nDownload: {rel_url}"
            sent = self.send_text(msg) and sent
        return sent


def _send_mock(url: str) -> int:
    class _FakeJob:
        def __init__(self, jid, kind, status, secs, why=""):
            self.id, self.kind, self.status, self.secs, self.why = jid, kind, status, secs, why

    n = DiscordNotifier(url)
    if not n.enabled:
        raise SystemExit("Set DISCORD_RELEASE_WEBHOOK or pass --discord-webhook URL")

    jobs = [
        _FakeJob("build:enemyai", "build", "PASS", 18.4),
        _FakeJob("build:softlock", "build", "PASS", 12.1),
        _FakeJob("build:Nioh3Training", "build", "PASS", 41.7),
        _FakeJob("build:tools/menu", "build", "PASS", 29.3),
        _FakeJob("EnemyAI:ai_sites_test", "test", "PASS", 6.2),
        _FakeJob("SoftLock:run_code_ready", "test", "PASS", 14.8),
        _FakeJob("Training:run_py_tests", "test", "PASS", 9.5),
        _FakeJob("guard:links", "test", "PASS", 3.1),
    ]
    info = {"affected": ["enemyai", "softlock", "Nioh3Training", "tools/menu"], "full_why": ""}

    print("1/4 Sending mock START embed...", flush=True)
    ok1 = n.notify_start("3.0.6-mock", "3.0.5", True, info, jobs, reuse_forge=True, updater_rebuilt=False)
    time.sleep(1.2)

    print("2/4 Sending mock BUILD & TESTS PASSED embed...", flush=True)
    ok2 = n.notify_tests("3.0.6-mock", jobs, duration_s=92.0)
    time.sleep(1.2)

    print("3/4 Sending mock PACKAGING COMPLETE embed...", flush=True)
    ok3 = n.notify_packaged("3.0.6-mock", duration_s=38.0, report={"assets": 147, "reused": 139})
    time.sleep(1.2)

    print("4/4 Sending mock RELEASE LIVE embed...", flush=True)
    stages = [
        {"stage": "setup+plan", "dur": 0.25},
        {"stage": "build+test", "dur": 1.53},
        {"stage": "package", "dur": 0.63},
        {"stage": "publish", "dur": 0.85},
        {"stage": "smoke", "dur": 0.42},
    ]
    notes_sample = Path(__file__).resolve().parents[2] / "release" / "notes-v3.0.5.md"
    ok4 = n.notify_done(
        "3.0.6-mock", True, 0, stages, total_min=3.68,
        notes_path=notes_sample if notes_sample.is_file() else None,
        news="[MOCK PREVIEW] 3.0.6-mock: Sample automated contributor release notification",
    )
    print(f"mock results: start={ok1} tests={ok2} package={ok3} done={ok4}")
    return 0 if all((ok1, ok2, ok3, ok4)) else 1


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    a.add_argument("--discord-webhook", default="")
    a.add_argument("--triggered-by", default="", help="Display nickname for Triggered By (or set RELEASE_ACTOR)")
    a.add_argument("--mock", action="store_true", help="Send a realistic mock release sequence to the webhook")
    o = a.parse_args(argv)
    if o.triggered_by:
        os.environ["RELEASE_ACTOR"] = o.triggered_by
    if o.mock:
        return _send_mock(o.discord_webhook or os.environ.get("DISCORD_RELEASE_WEBHOOK", ""))
    a.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
