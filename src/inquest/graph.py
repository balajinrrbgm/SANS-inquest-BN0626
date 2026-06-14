"""A tiny, dependency-free state-graph engine (LangGraph-compatible shape).

Multi-agent submissions are expected to use a framework such as LangGraph. To
keep Inquest reproducible offline with zero third-party dependencies, we ship a
minimal engine whose API deliberately mirrors LangGraph's
(:meth:`add_node`, :meth:`add_edge`, :meth:`add_conditional_edges`,
:meth:`set_entry`, :meth:`compile`, :meth:`invoke`). Porting the same node
functions to real LangGraph is mechanical, and an adapter is provided under the
``langgraph`` extra (see ``docs/ARCHITECTURE.md``).

A node is ``Callable[[State], State]``. A conditional edge router is
``Callable[[State], str]`` whose return value is looked up in a mapping to the
next node. ``END`` terminates the run. A hard step cap prevents runaway loops —
the multi-agent failure mode the brief explicitly warns about.
"""

from __future__ import annotations

from typing import Callable, Generic, TypeVar

State = TypeVar("State")

END = "__end__"


class StateGraph(Generic[State]):
    def __init__(self) -> None:
        self._nodes: dict[str, Callable[[State], State]] = {}
        self._edges: dict[str, str] = {}
        self._cond: dict[str, tuple[Callable[[State], str], dict[str, str]]] = {}
        self._entry: str | None = None

    def add_node(self, name: str, fn: Callable[[State], State]) -> "StateGraph[State]":
        if name in self._nodes:
            raise ValueError(f"duplicate node {name!r}")
        self._nodes[name] = fn
        return self

    def set_entry(self, name: str) -> "StateGraph[State]":
        self._entry = name
        return self

    def add_edge(self, src: str, dst: str) -> "StateGraph[State]":
        self._edges[src] = dst
        return self

    def add_conditional_edges(
        self, src: str, router: Callable[[State], str], mapping: dict[str, str]
    ) -> "StateGraph[State]":
        self._cond[src] = (router, mapping)
        return self

    def compile(self, max_steps: int = 64) -> "CompiledGraph[State]":
        if self._entry is None:
            raise ValueError("no entry node set")
        missing = set(self._edges.values()) | {
            d for _, m in self._cond.values() for d in m.values()
        }
        for nxt in missing:
            if nxt != END and nxt not in self._nodes:
                raise ValueError(f"edge points to unknown node {nxt!r}")
        return CompiledGraph(self._nodes, self._edges, self._cond, self._entry, max_steps)


class CompiledGraph(Generic[State]):
    def __init__(self, nodes, edges, cond, entry, max_steps):
        self._nodes = nodes
        self._edges = edges
        self._cond = cond
        self._entry = entry
        self._max_steps = max_steps
        self.path: list[str] = []

    def invoke(self, state: State) -> State:
        self.path = []
        current = self._entry
        steps = 0
        while current != END:
            steps += 1
            if steps > self._max_steps:
                raise RuntimeError(
                    f"graph exceeded max_steps={self._max_steps}; aborting to prevent a "
                    "runaway agent loop"
                )
            self.path.append(current)
            state = self._nodes[current](state)
            current = self._next(current, state)
        return state

    def _next(self, current: str, state: State) -> str:
        if current in self._cond:
            router, mapping = self._cond[current]
            key = router(state)
            if key not in mapping:
                raise KeyError(f"router for {current!r} returned unmapped key {key!r}")
            return mapping[key]
        return self._edges.get(current, END)
