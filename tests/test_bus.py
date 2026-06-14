from inquest.bus import MessageBus, estimate_tokens


def test_estimate_tokens_floor():
    assert estimate_tokens("") == 1
    assert estimate_tokens("a" * 40) == 10


def test_post_assigns_increasing_seq_and_tracks_tokens():
    bus = MessageBus()
    m1 = bus.post(sender="A", recipient="B", kind="claim", subject="s", summary="hello world")
    m2 = bus.post(sender="B", recipient="A", kind="ruling", subject="s2", summary="ok")
    assert m1.seq == 1 and m2.seq == 2
    assert bus.total_tokens == bus.tokens_in + bus.tokens_out
    assert bus.total_tokens > 0


def test_transcript_shape():
    bus = MessageBus()
    bus.post(sender="A", recipient="B", kind="claim", subject="s", summary="x", refs=["C-001"])
    t = bus.transcript()
    assert t[0]["sender"] == "A"
    assert t[0]["refs"] == ["C-001"]


def test_bus_writes_fresh_jsonl(tmp_path):
    path = tmp_path / "msgs.jsonl"
    bus = MessageBus(path)
    bus.post(sender="A", recipient="B", kind="claim", subject="s", summary="y")
    lines = path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    # a second bus on the same path starts fresh
    MessageBus(path)
    assert path.read_text(encoding="utf-8") == ""
