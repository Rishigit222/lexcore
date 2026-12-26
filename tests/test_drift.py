import json
import shutil
from datetime import date

import pytest

from lexcore import drift, registry
from lexcore.hashing import text_sha256
from lexcore.ingest import core
from lexcore.ingest.core import read_corpus
from lexcore.ingest.http import FetchBlocked, FetchError, FetchRateLimited
from lexcore.lookup import Lookup

from .conftest import CORPUS, REPO

S21 = "legislation-uk/ukpga-2000-8-section-21.jsonl"


def entry():
    return drift.resolve_doc(CORPUS, "ukpga/2000/8/section/21")


def test_resolve_doc_by_name_path_or_stem():
    for name in ("ukpga/2000/8/section/21", S21, S21[:-6], "ukpga-2000-8-section-21"):
        assert drift.resolve_doc(CORPUS, name)["path"] == S21
    with pytest.raises(KeyError):
        drift.resolve_doc(CORPUS, "nope")


def test_unchanged_text_is_not_drift():
    pinned = read_corpus(CORPUS / S21)
    d = drift.compare(entry(), pinned, json.loads(json.dumps(pinned)))
    assert d.status == "unchanged" and not d.changed


def amended():
    pinned = read_corpus(CORPUS / S21)
    fresh = json.loads(json.dumps(pinned))
    p = next(x for x in fresh if x["id"].endswith("21(3)"))
    p["text"] = p["text"].replace("capable of having", "likely to have")
    p["sha256"] = text_sha256(p["text"])
    fresh.append({**fresh[-1], "id": fresh[-1]["id"] + "(new)"})
    return pinned, fresh


def test_changed_provision_is_drift_with_diff_and_citers():
    pinned, fresh = amended()
    d = drift.compare(entry(), pinned, fresh)
    assert d.status == "drift"
    assert [c["id"] for c in d.changed] == ["legislation-uk:ukpga/2000/8/section/21(3)"]
    assert any(ln.startswith("+") and "likely to have" in ln for ln in d.changed[0]["diff"])
    assert d.added and not d.removed
    body = drift.issue_body(d, registry.citers(REPO), "https://example.invalid/run")
    assert body.startswith(drift.issue_marker(d))
    assert "Nothing has been re-pinned" in body
    assert "uk.fsma.s21.territorial-limit" in body and "Lexcore.UK.FSMA.S21" in body
    assert "```diff" in body
    assert drift.issue_title(d) == "Source drift: legislation-uk ukpga/2000/8/section/21"


def test_withheld_text_is_never_put_in_an_issue():
    pinned, fresh = amended()
    e = {**entry(), "store_text": False}
    d = drift.compare(e, pinned, fresh)
    assert "diff" not in d.changed[0]
    assert "likely to have" not in drift.issue_body(d, {})


def test_withheld_text_has_no_diff_or_cut_note():
    pinned, fresh = amended()
    e = {**entry(), "store_text": False}
    d = drift.compare(e, pinned, fresh)
    assert d.changed and "diff" not in d.changed[0]
    body = drift.issue_body(d, {})
    assert "```diff" not in body
    assert "likely to have" not in body
    assert "diff cut" not in body
    assert "diffs for" not in body


def test_issue_body_says_when_added_and_removed_lists_are_cut():
    d = drift.DocDrift(S21, "legislation-uk", "ukpga/2000/8/section/21", "drift")
    d.added = [f"uk:{i}" for i in range(60)]
    d.removed = [f"uk:old-{i}" for i in range(55)]
    body = drift.issue_body(d, {})
    added_section, removed_section = body.split("### Removed at source")
    fetch = "run lexcore fetch ukpga/2000/8/section/21 --json PATH for the full list"
    assert added_section.count("- `uk:") == 50
    assert f"- ... and 10 more ({fetch})" in added_section
    assert removed_section.count("- `uk:old-") == 50
    assert f"- ... and 5 more ({fetch})" in removed_section


def test_issue_body_says_when_a_diff_is_cut():
    pinned, fresh = amended()
    d = drift.compare(entry(), pinned, fresh)
    d.changed[0]["diff"] = [f"+line {i}" for i in range(drift.MAX_DIFF_LINES + 3)]
    body = drift.issue_body(d, {})
    assert "```diff" in body
    assert f"... diff cut after {drift.MAX_DIFF_LINES} lines" in body
    assert f"+line {drift.MAX_DIFF_LINES - 1}" in body
    assert f"+line {drift.MAX_DIFF_LINES}" not in body


def test_issue_body_says_when_the_diff_budget_runs_out():
    d = drift.DocDrift(S21, "legislation-uk", "ukpga/2000/8/section/21", "drift")
    d.changed = [
        {
            "id": f"uk:{i}",
            "pinned_sha256": "a",
            "source_sha256": "b",
            "diff": [f"+{i}-{j}" for j in range(drift.MAX_DIFF_LINES)],
        }
        for i in range(6)
    ]
    body = drift.issue_body(d, {})
    assert body.count("```diff") == 4
    assert "diffs for 2 more changed provisions not shown" in body
    assert "160-line diff budget" in body


def test_result_lines_say_when_the_changed_list_is_cut():
    d = drift.DocDrift(S21, "legislation-uk", "ukpga/2000/8/section/21", "drift")
    d.changed = [
        {"id": f"uk:{i}", "pinned_sha256": "a", "source_sha256": "b", "diff": []} for i in range(25)
    ]
    lines = drift.result_lines(d)
    assert lines[0].endswith("25 changed, 0 added, 0 removed")
    assert sum(1 for ln in lines if ln.startswith("    changed ")) == 20
    assert "    ... and 5 more changed provisions (see --json PATH for all)" in lines
    assert "uk:20" not in "\n".join(lines)


def test_result_lines_say_when_a_diff_is_cut():
    d = drift.DocDrift(S21, "legislation-uk", "ukpga/2000/8/section/21", "drift")
    d.changed = [
        {
            "id": "uk:1",
            "pinned_sha256": "a",
            "source_sha256": "b",
            "diff": [f"+{i}" for i in range(drift.MAX_DIFF_PREVIEW_LINES + 18)],
        }
    ]
    lines = drift.result_lines(d)
    assert sum(1 for ln in lines if ln.startswith("      +")) == drift.MAX_DIFF_PREVIEW_LINES
    assert "      ... 18 more diff lines" in lines


def test_result_lines_add_no_cut_note_when_the_list_fits():
    pinned, fresh = amended()
    d = drift.compare(entry(), pinned, fresh)
    lines = drift.result_lines(d)
    assert not any("more" in ln for ln in lines)
    body = drift.issue_body(d, {})
    assert "more (" not in body and "diff cut" not in body and "diffs for" not in body


def test_result_lines_use_the_json_path_when_one_is_given():
    d = drift.DocDrift(S21, "legislation-uk", "ukpga/2000/8/section/21", "drift")
    d.changed = [
        {"id": f"uk:{i}", "pinned_sha256": "a", "source_sha256": "b", "diff": []} for i in range(21)
    ]
    lines = drift.result_lines(d, "drift.json")
    assert "    ... and 1 more changed provision (see --json drift.json for all)" in lines


def drift_with_changed(n, diff_lines=0):
    d = drift.DocDrift(S21, "legislation-uk", "ukpga/2000/8/section/21", "drift")
    d.changed = [
        {
            "id": f"uk:{i}",
            "pinned_sha256": "a",
            "source_sha256": "b",
            "diff": [f"+{i}-{j}" for j in range(diff_lines)],
        }
        for i in range(n)
    ]
    return d


def test_changed_list_has_no_cut_note_at_20_and_one_at_21():
    lines20 = drift.result_lines(drift_with_changed(20))
    assert sum(1 for ln in lines20 if ln.startswith("    changed ")) == 20
    assert not any("more changed" in ln for ln in lines20)
    lines21 = drift.result_lines(drift_with_changed(21))
    assert sum(1 for ln in lines21 if ln.startswith("    changed ")) == 20
    assert "    ... and 1 more changed provision (see --json PATH for all)" in lines21


def test_diff_preview_has_no_cut_note_at_12_lines_and_one_at_13():
    lines12 = drift.result_lines(drift_with_changed(1, 12))
    assert not any("more diff line" in ln for ln in lines12)
    lines13 = drift.result_lines(drift_with_changed(1, 13))
    assert "      ... 1 more diff line" in lines13


def test_issue_diff_cut_note_absent_at_40_lines_and_present_at_41():
    d40 = drift_with_changed(1, drift.MAX_DIFF_LINES)
    assert "diff cut" not in drift.issue_body(d40, {})
    d41 = drift_with_changed(1, drift.MAX_DIFF_LINES + 1)
    assert f"... diff cut after {drift.MAX_DIFF_LINES} lines" in drift.issue_body(d41, {})


def test_added_and_removed_lists_are_cut_only_past_50():
    d = drift_with_changed(1)
    d.added = [f"uk:new-{i}" for i in range(50)]
    d.removed = [f"uk:old-{i}" for i in range(50)]
    body50 = drift.issue_body(d, {})
    assert "more (run lexcore fetch" not in body50
    d.added.append("uk:new-50")
    d.removed.append("uk:old-50")
    body51 = drift.issue_body(d, {})
    assert body51.count("- ... and 1 more (run lexcore fetch") == 2


@pytest.mark.parametrize(
    "exc,status",
    [
        (FetchBlocked("HTTP 403 from x"), "check_by_hand"),
        (FetchRateLimited("HTTP 429 (rate limited) for x"), "check_by_hand"),
        (FetchError("giving up on x"), "error"),
    ],
)
def test_refusals_are_not_drift(monkeypatch, exc, status):
    def boom(*a, **k):
        raise exc

    monkeypatch.setattr(core, "ingest", boom)
    d = drift.check_doc(CORPUS, entry(), fetcher=object())
    assert d.status == status and not d.changed


@pytest.mark.parametrize(
    "entry, days, expected",
    [
        ({"checked_at": "2026-12-16"}, 7, False),
        ({"checked_at": "2026-12-15"}, 7, True),
        ({}, 7, True),
        ({"checked_at": ""}, 7, True),
        ({"checked_at": "2026-12-24"}, 7, True),
        ({"checked_at": "2026-12-16T10:00:00Z"}, 7, False),
        ({"checked_at": "2026-12-23"}, 0, False),
        ({"checked_at": "2026-12-22"}, 0, True),
    ],
)
def test_stale_date_boundaries(tmp_path, entry, days, expected):
    manifest = {"schema": "lexcore-corpus-manifest/1", "docs": [entry]}
    (tmp_path / "MANIFEST.json").write_text(json.dumps(manifest))
    assert bool(drift.stale(tmp_path, days, today=date(2026, 12, 23))) is expected


def test_stale_and_drift_status_agree_on_future_check(tmp_path):
    today = date(2026, 12, 23)
    lookup = Lookup(CORPUS)
    doc = lookup.manifest["docs"][0]
    doc["checked_at"] = "2026-12-24"
    (tmp_path / "MANIFEST.json").write_text(json.dumps(lookup.manifest))

    status = lookup.drift_status(days=30, today=today)
    assert status["documents"][0]["days_since_check"] == -1
    assert doc["path"] in status["stale"]
    assert status["stale"] == [e["path"] for e in drift.stale(tmp_path, days=30, today=today)]


def test_record_and_stale(tmp_path):
    root = tmp_path / "corpus"
    shutil.copytree(CORPUS, root)
    data = json.loads((root / "MANIFEST.json").read_text())
    for d in data["docs"]:
        d["checked_at"] = None
    (root / "MANIFEST.json").write_text(json.dumps(data))
    ok = drift.DocDrift(S21, "legislation-uk", "ukpga/2000/8/section/21", "unchanged")
    bad = drift.DocDrift("eurlex/32023R1114.jsonl", "eurlex", "32023R1114", "check_by_hand")
    assert drift.record(root, [ok, bad], date(2026, 12, 1)) == [S21]
    m = {d["path"]: d for d in json.loads((root / "MANIFEST.json").read_text())["docs"]}
    assert m[S21]["checked_at"] == "2026-12-01"
    assert m["eurlex/32023R1114.jsonl"]["checked_at"] is None
    stale = {d["path"] for d in drift.stale(root, 30, date(2026, 12, 16))}
    assert S21 not in stale and "eurlex/32023R1114.jsonl" in stale
    assert S21 in {d["path"] for d in drift.stale(root, 10, date(2026, 12, 16))}
