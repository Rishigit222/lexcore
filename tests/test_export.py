import json

import pytest

from lexcore.cli import main


def test_export(tmp_path, capsys):
    records = [
        {"doc": "B", "id": "b", "path": ["part", "2"]},
        {"doc": "A", "id": "a", "path": ["part", "1"]},
    ]
    lines = [json.dumps(row) + "\n" for row in records]
    (tmp_path / "input.jsonl").write_text("".join(lines), encoding="utf-8")
    args = ["--corpus", str(tmp_path), "export", "--jsonl"]
    output = tmp_path / "out.txt"
    for _ in range(2):
        assert main([*args, "-o", str(output)]) == 0
        assert output.read_bytes() == "".join(reversed(lines)).encode()
    for spec in ("doc=A", "id=a*", "path=part/1", "doc=A,id=*"):
        assert main([*args, "--filter", spec]) == 0
        assert capsys.readouterr().out == lines[1]
    assert main([*args, "--filter", "doc=A,id=b"]) == 0
    result = capsys.readouterr()
    assert result.out == ""
    assert result.err == "no provisions matched --filter doc=A,id=b\n"
    with pytest.raises(SystemExit) as exc:
        main([*args, "--filter", "unknown=value"])
    assert exc.value.code == 2


def test_export_names_the_malformed_line(tmp_path, capsys):
    bad = tmp_path / "input.jsonl"
    bad.write_text('{"id": "a"}\n\n{"id": "x"\n', encoding="utf-8")
    assert main(["--corpus", str(tmp_path), "export", "--jsonl"]) == 1
    result = capsys.readouterr()
    assert result.out == ""
    assert result.err.startswith(f"error: {bad}:3: invalid JSON (")
    assert result.err.count("\n") == 1


@pytest.mark.parametrize("destination", ["directory", "missing-parent"])
def test_export_reports_unwritable_destination(tmp_path, capsys, destination):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    output = tmp_path if destination == "directory" else tmp_path / "missing" / "out.jsonl"
    assert main(["--corpus", str(corpus), "export", "--jsonl", "-o", str(output)]) == 1
    captured = capsys.readouterr()
    assert str(output) in captured.err
    assert captured.out == ""
