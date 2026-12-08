import io
import json

from weekbrief.cli import make_approver


def test_auto_yes_approves_and_logs(tmp_path, capsys):
    log = tmp_path / "approvals.jsonl"
    approve = make_approver(True, log)
    assert approve("save_update", {"markdown": "# T\nbody"}, "writes a file") is True
    rec = json.loads(log.read_text().splitlines()[0])
    assert rec["tool"] == "save_update" and rec["details"]["markdown"].startswith("# T")
    err = capsys.readouterr().err
    assert "Approval needed: save_update" in err and "# T" in err and "approved (--yes)" in err


def test_interactive_answers(monkeypatch, capsys):
    approve = make_approver(False, None)
    for answer, expected in [("y", True), ("YES", True), ("n", False), ("", False), ("maybe", False)]:
        monkeypatch.setattr("builtins.input", lambda _="", a=answer: a)
        assert approve("save_update", {}, "") is expected


def test_approver_tolerates_odd_arguments(capsys):
    approve = make_approver(True, None)
    assert approve() is True
    assert approve("x", "not a dict") is True
