import pytest

from inquest.graph import END, StateGraph


def test_compile_requires_entry():
    g = StateGraph()
    g.add_node("a", lambda s: s)
    with pytest.raises(ValueError):
        g.compile()


def test_edge_to_unknown_node_rejected():
    g = StateGraph()
    g.add_node("a", lambda s: s)
    g.set_entry("a")
    g.add_edge("a", "ghost")
    with pytest.raises(ValueError):
        g.compile()


def test_linear_run_tracks_path():
    g = StateGraph()
    g.add_node("a", lambda s: s + ["a"])
    g.add_node("b", lambda s: s + ["b"])
    g.set_entry("a")
    g.add_edge("a", "b")
    g.add_edge("b", END)
    compiled = g.compile()
    out = compiled.invoke([])
    assert out == ["a", "b"]
    assert compiled.path == ["a", "b"]


def test_conditional_router():
    g = StateGraph()
    g.add_node("a", lambda s: s)
    g.add_node("loop", lambda s: s)
    g.add_node("done", lambda s: s)
    g.set_entry("a")
    g.add_conditional_edges("a", lambda s: "x", {"x": "done", "y": "loop"})
    g.add_edge("loop", "a")
    g.add_edge("done", END)
    compiled = g.compile()
    compiled.invoke(None)
    assert compiled.path == ["a", "done"]


def test_max_steps_caps_runaway_loop():
    """A cyclic graph must abort rather than loop forever (the brief's warning)."""
    g = StateGraph()
    g.add_node("a", lambda s: s)
    g.add_node("b", lambda s: s)
    g.set_entry("a")
    g.add_edge("a", "b")
    g.add_edge("b", "a")  # infinite cycle, never reaches END
    compiled = g.compile(max_steps=10)
    with pytest.raises(RuntimeError, match="runaway"):
        compiled.invoke(None)


def test_router_unmapped_key_raises():
    g = StateGraph()
    g.add_node("a", lambda s: s)
    g.add_node("done", lambda s: s)
    g.set_entry("a")
    g.add_conditional_edges("a", lambda s: "bogus", {"ok": "done"})
    g.add_edge("done", END)
    compiled = g.compile()
    with pytest.raises(KeyError):
        compiled.invoke(None)
