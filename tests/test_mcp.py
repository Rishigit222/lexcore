import io
import json

from lexcore import registry
from lexcore.lookup import Lookup
from lexcore.mcp import TOOLS, Server

from .conftest import CORPUS

S21_3 = "legislation-uk:ukpga/2000/8/section/21(3)"


def rpc(*msgs):
    out = io.StringIO()
    Server(CORPUS).serve(io.StringIO("".join(json.dumps(m) + "\n" for m in msgs)), out)
    return [json.loads(line) for line in out.getvalue().splitlines()]


def call(name, i=1, **args):
    msg = {"jsonrpc": "2.0", "id": i, "method": "tools/call"}
    msg["params"] = {"name": name, "arguments": args}
    return msg


def read_resource(uri):
    return {"jsonrpc": "2.0", "id": 1, "method": "resources/read", "params": {"uri": uri}}


def listed_resources():
    (reply,) = rpc({"jsonrpc": "2.0", "id": 1, "method": "resources/list"})
    return {r["uri"]: r for r in reply["result"]["resources"]}


def test_handshake_and_tools_are_read_only():
    init = {"jsonrpc": "2.0", "id": 1, "method": "initialize"}
    init["params"] = {"protocolVersion": "2025-06-18", "capabilities": {}}
    note = {"jsonrpc": "2.0", "method": "notifications/initialized"}
    r = rpc(init, note, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert len(r) == 2  # no reply to the notification
    assert r[0]["result"]["protocolVersion"] == "2025-06-18"
    assert r[0]["result"]["serverInfo"]["name"] == "lexcore"
    assert "resources" in r[0]["result"]["capabilities"]
    tools = r[1]["result"]["tools"]
    assert {t["name"] for t in tools} == {
        "get_provision",
        "search_provisions",
        "list_observations",
        "check_marker_coverage",
        "coverage_summary",
        "drift_status",
    }
    assert all(t["annotations"]["readOnlyHint"] for t in TOOLS)


def test_markdown_resources():
    resources = listed_resources()
    for name in ("FORMALISATION.md", "SEMANTICS.md"):
        uri = f"lexcore://docs/{name}"
        assert resources[uri]["mimeType"] == "text/markdown"
        (reply,) = rpc(read_resource(uri))
        text = (CORPUS.resolve().parent / name).read_text(encoding="utf-8")
        assert reply["result"]["contents"] == [
            {"uri": uri, "mimeType": "text/markdown", "text": text}
        ]


def test_observation_resource_matches_cli_report():
    module = "Lexcore.UK.FSMA.S21"
    uri = f"lexcore://observations/{module}"
    assert listed_resources()[uri]["mimeType"] == "text/plain"
    (reply,) = rpc(read_resource(uri))
    report = registry.render_observations(CORPUS.resolve().parent, module)
    assert report.strip()
    assert reply["result"]["contents"] == [{"uri": uri, "mimeType": "text/plain", "text": report}]


def test_module_without_report_returns_not_found(monkeypatch):
    # The CLI accepts prefixes. A child report must not stand in for the parent's.
    module = "Lexcore.UK.FSMA"
    modules = [
        {"module": module, "observations": []},
        {"module": f"{module}.S21", "observations": [{"id": "example"}]},
    ]
    monkeypatch.setattr(Lookup, "modules", lambda self: modules)
    uri = f"lexcore://observations/{module}"
    assert uri not in listed_resources()
    (reply,) = rpc(read_resource(uri))
    assert "result" not in reply
    assert reply["error"]["code"] == -32002
    assert "not found" in reply["error"]["message"].lower()
    assert uri in reply["error"]["message"]


def test_unknown_resource():
    for uri in ("lexcore://docs/../README.md", "lexcore://observations/Unknown"):
        (reply,) = rpc(read_resource(uri))
        assert reply["error"]["code"] == -32002


def test_invalid_resource_uri():
    (reply,) = rpc(read_resource(42))
    assert reply["error"]["code"] == -32602


def test_get_provision_returns_verbatim_text_and_hash():
    (r,) = rpc(call("get_provision", id=S21_3))
    p = r["result"]["structuredContent"]
    assert p["sha256"] == "e45adcda6376975cbae854827e6b22a0449691a6b7b778be3aef63f28bd212d2"
    assert p["sha256_verified"] is True and p["jurisdiction"] == "gb"
    assert p["text"].startswith("In the case of a communication originating outside")
    assert any(c["module"] == "Lexcore.UK.FSMA.S21" for c in p["cited_by"])


def test_unknown_id_is_a_tool_error_with_suggestions():
    (r,) = rpc(call("get_provision", id="legislation-uk:ukpga/2000/8/section/21(9"))
    assert r["result"]["isError"] is True
    assert "section/21(9)" in r["result"]["content"][0]["text"]


def test_bad_arguments_and_unknown_tool():
    (r,) = rpc(call("get_provision", id=3))
    assert r["result"]["isError"] is True
    (r,) = rpc(call("get_provision", nope="x"))
    assert r["result"]["isError"] is True
    (r,) = rpc(call("delete_everything"))
    assert r["error"]["code"] == -32602


def test_integer_arguments_reject_booleans_and_out_of_range_values():
    cases = [
        call("search_provisions", query="the", limit=True),
        call("search_provisions", query="the", limit=0),
        call("search_provisions", query="the", limit=101),
        call("drift_status", days=False),
    ]
    for msg in cases:
        (r,) = rpc(msg)
        assert r["result"]["isError"] is True, msg
    (r,) = rpc(call("search_provisions", query="the", limit=True))
    assert "must be an integer" in r["result"]["content"][0]["text"]
    (r,) = rpc(call("search_provisions", query="the", limit=101))
    assert "must be at most 100" in r["result"]["content"][0]["text"]
    (r,) = rpc(call("search_provisions", query="the", limit=100))
    assert r["result"].get("isError") is not True


def test_search_provisions_schema_declares_its_maximum_limit():
    tool = next(t for t in TOOLS if t["name"] == "search_provisions")
    assert tool["inputSchema"]["properties"]["limit"]["maximum"] == 100
    assert "at most 100" in tool["description"]


def test_search_observations_coverage_drift():
    r = rpc(
        call("search_provisions", 1, query="holding period", jurisdiction="us", limit=5),
        call("list_observations", 2, provision="legislation-uk:ukpga/2000/8/section/21(2)"),
        call("check_marker_coverage", 3, module="Lexcore.UK.FSMA.S21"),
        call("coverage_summary", 4),
        call("drift_status", 5, days=36500),
    )
    hits = r[0]["result"]["structuredContent"]["results"]
    assert hits and all(h["id"].startswith("ecfr:17-CFR-230.144") for h in hits)
    obs = r[1]["result"]["structuredContent"]["observations"]
    assert "uk.fsma.s21.authorised-person" in {o["id"] for o in obs}
    cov = r[2]["result"]["structuredContent"]
    assert cov["markers"] > 0 and len(cov["rows"]) == cov["markers"]
    s21_3 = [x for x in cov["rows"] if x["provision"] == S21_3]
    assert s21_3 and all(x["candidate_observations"] for x in s21_3)
    js = {j["code"]: j for j in r[3]["result"]["structuredContent"]["jurisdictions"]}
    assert "Lexcore.UK.FSMA.S21" in js["gb"]["modules"] and js["eu"]["provisions"] > 0
    drift = r[4]["result"]["structuredContent"]
    never = [d["path"] for d in drift["documents"] if not d["checked_at"]]
    assert drift["stale"] == never  # with a 100-year threshold, only never-checked documents


def test_withheld_text_is_never_returned():
    lk = Lookup(CORPUS)
    p = next(q for q in lk.corpus.provisions.values() if not q.container)
    p.store_text = False
    rec = lk.provision(p.id)
    assert rec["text"] is None and rec["sha256_verified"] is None
    hits = lk.search(p.id)
    assert hits and hits[0]["snippet"] is None
    # a container has no text to withhold: its hash is checked against its children's hashes
    c = next(q for q in lk.corpus.provisions.values() if q.container)
    c.store_text = False
    rec = lk.provision(c.id)
    assert rec["text"] is None and rec["container"] and rec["sha256_verified"] is True


def test_jurisdiction_is_inferred_from_the_register_for_new_sources():
    lk = Lookup(CORPUS)
    cases = {
        "https://raw.githubusercontent.com/justicecanada/laws-lois-xml/main/eng/acts/B.xml": "ca",
        "https://www.legislation.gov.au/C2004A00001/latest/text": "au",
        "https://elaws.e-gov.go.jp/document?lawid=1": "jp",
        "https://www.elegislation.gov.hk/hk/cap571": "hk",
        "https://eur-lex.europa.eu/eli/reg/2023/1114/oj": "eu",
    }
    for url, code in cases.items():
        assert lk.jurisdiction_of_source("not-in-the-table", url) == code, url
    assert lk.jurisdiction_of_source("not-in-the-table", "https://example.org/x") is None


S21_1 = "legislation-uk:ukpga/2000/8/section/21(1)"


def test_get_provision_lists_direct_children_of_an_opening_clause():
    # s21(1) is an opening clause; its paragraphs (a) and (b) are separate provisions (#86).
    (r,) = rpc(call("get_provision", id=S21_1))
    p = r["result"]["structuredContent"]
    assert not p["container"] and p["text"].endswith("invitation or inducement to")
    assert p["children"] == [f"{S21_1}(a)", f"{S21_1}(b)"]
    # Following the children completes the sentence the skill quotes.
    texts = [p["text"]]
    for i, child in enumerate(p["children"], start=2):
        (c,) = rpc(call("get_provision", i, id=child))
        c = c["result"]["structuredContent"]
        assert c["children"] == [] and c["sha256_verified"] is True
        texts.append(c["text"])
    quote = " ".join(texts)
    assert "engage in investment activity" in quote
    assert quote.endswith("to engage in claims management activity.")


def test_children_are_direct_only_and_leaves_have_none():
    lk = Lookup(CORPUS)
    section = lk.provision("legislation-uk:ukpga/2000/8/section/21")
    assert section["container"] and S21_1 in section["children"]
    assert f"{S21_1}(a)" not in section["children"]  # a grandchild, not a direct child
    assert lk.provision(S21_3)["children"] == []


def test_cite_skill_quotes_s21_1_and_its_paragraphs_verbatim():
    # The skill's opening-clause example must be the corpus text, not a retyped copy.
    skill = (CORPUS.resolve().parent / "skills/lexcore-cite/SKILL.md").read_text(encoding="utf-8")
    lk = Lookup(CORPUS)
    for pid in (S21_1, f"{S21_1}(a)", f"{S21_1}(b)"):
        assert f"> {lk.provision(pid)['text']}\n\n{pid}," in skill
    assert "children" in skill and "truncated" in skill
