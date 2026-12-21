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
