from airgap.audit.log import AuditLog


def test_chain_verifies(tmp_path):
    log = AuditLog(tmp_path / "a.jsonl")
    log.write("r1", "run_start", {"x": 1})
    log.write("r1", "run_end", {"y": 2})
    assert log.verify()


def test_tampering_detected(tmp_path):
    p = tmp_path / "a.jsonl"
    log = AuditLog(p)
    log.write("r1", "run_start", {"x": 1})
    log.write("r1", "run_end", {"y": 2})
    p.write_text(p.read_text().replace('"x": 1', '"x": 999'))
    assert not log.verify()
