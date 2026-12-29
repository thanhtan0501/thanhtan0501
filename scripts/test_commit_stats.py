#!/usr/bin/env python3
import datetime as dt
import urllib.parse
from unittest import mock

import update_commit_stats
from update_commit_stats import collect_commits, render_stats, summarize_commits


def fake_commit(sha, timestamp, login="thanhtan0501", parents=None, author_type="User"):
    return {
        "sha": sha,
        "author": {"login": login, "type": author_type},
        "parents": [{"sha": parent} for parent in (parents or ["parent"])],
        "commit": {"author": {"date": timestamp}},
    }


def fake_repo(full_name, **flags):
    return {"name": full_name.split("/")[1], "full_name": full_name, **flags}


def test_collection():
    calls = []
    repos = {
        "/users/thanhtan0501/repos": [
            fake_repo("thanhtan0501/public"),
            fake_repo("thanhtan0501/hidden", private=True),
        ],
        "/orgs/example-org/repos": [
            fake_repo("example-org/api", private=True),
            fake_repo("example-org/forked", private=True, fork=True),
            fake_repo("example-org/old", private=True, archived=True),
        ],
        "/orgs/empty-org/repos": [],
    }

    def fake_api(url, token):
        path = urllib.parse.urlparse(url).path
        calls.append((path, token))
        if path in repos:
            return repos[path]
        return [fake_commit(path, "2026-01-01T06:00:00Z")]

    public = ("/repos/thanhtan0501/public/commits", "public-token")
    private = ("/repos/example-org/api/commits", "stats-token")
    with mock.patch.object(update_commit_stats, "api_json", fake_api):
        assert len(collect_commits("thanhtan0501", "public-token")) == 1
        assert [call for call in calls if call[0].endswith("/commits")] == [public]

        calls.clear()
        commits = collect_commits("thanhtan0501", "public-token", ["example-org"], "stats-token")
        assert len(commits) == 2
        assert [call for call in calls if call[0].endswith("/commits")] == [public, private]

        # Misconfiguration must fail instead of silently publishing partial totals.
        for orgs, token in ((["example-org"], None), ([], "stats-token"), (["empty-org"], "stats-token")):
            try:
                collect_commits("thanhtan0501", "public-token", orgs, token)
            except ValueError as error:
                assert "-org" not in str(error)
            else:
                raise AssertionError("expected ValueError")


def main():
    test_collection()
    commits = [
        fake_commit("morning", "2026-01-01T00:00:00Z"),  # 07:00 local
        fake_commit("daytime", "2026-01-01T06:00:00Z"),  # 13:00 local
        fake_commit("evening", "2026-01-01T12:00:00Z"),  # 19:00 local
        fake_commit("night", "2026-01-01T17:00:00Z"),  # 00:00 local next day
        fake_commit("duplicate", "2026-01-02T06:00:00Z"),
        fake_commit("duplicate", "2026-01-02T06:00:00Z"),
        fake_commit("merge", "2026-01-03T06:00:00Z", parents=["a", "b"]),
        fake_commit("bot", "2026-01-04T06:00:00Z", login="dependabot[bot]", author_type="Bot"),
        fake_commit("other-user", "2026-01-05T06:00:00Z", login="someone-else"),
    ]
    summary = summarize_commits(commits, "thanhtan0501")
    assert summary["total"] == 5
    assert summary["time"] == {"Morning": 1, "Daytime": 2, "Evening": 1, "Night": 1}
    assert summary["weekday"] == {
        "Monday": 0,
        "Tuesday": 0,
        "Wednesday": 0,
        "Thursday": 3,
        "Friday": 2,
        "Saturday": 0,
        "Sunday": 0,
    }
    rendered = render_stats(summary)
    assert "I'm Most Active in the Daytime" in rendered
    assert "I'm Most Active in the Daytime 🌆" not in rendered
    assert 'width="28" height="28"' in rendered
    assert "I'm Most Productive on Thursday" in rendered
    assert "Based on " not in rendered
    assert "Time buckets:" not in rendered
    assert "Bars are scaled" not in rendered
    assert "TIME_HEADING_ICON" not in rendered
    assert "<img src=\"https://github.com/Anmol-Baranwal/Cool-GIFs-For-GitHub/assets/" in rendered
    assert "212750672-2f3f2b50-c84f-4ed8-a60a-849ae69ff9df.gif" in rendered
    assert "START_COMMIT_STATS" in rendered and "END_COMMIT_STATS" in rendered
    print("commit stats tests: passed")


if __name__ == "__main__":
    main()
