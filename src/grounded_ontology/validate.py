"""Load the combined Engram and Recall vocabulary and validate graphs against it."""

from pathlib import Path
from typing import NamedTuple

from pyshacl import validate
from rdflib import Graph, Namespace

ENG = Namespace("https://kairose-master.github.io/engram-ontology/ns#")
REC = Namespace("https://w3id.org/grounded-memory/recall#")

# Wheels carry the Turtle files in _data; a source checkout has them at its root.
_PACKAGED = Path(__file__).parent / "_data"
_ROOT = _PACKAGED if _PACKAGED.is_dir() else Path(__file__).resolve().parents[2]


class ValidationResult(NamedTuple):
    """Outcome of a SHACL validation."""

    conforms: bool
    report_graph: Graph
    report_text: str


def _load(*paths: str) -> Graph:
    graph = Graph()
    for path in paths:
        graph.parse(_ROOT / path, format="turtle")
    return graph


def load_combined_ontology() -> Graph:
    """Return the vendored Engram Ontology merged with the Recall extension."""
    return _load("vendor/engram-ontology/engram.ttl", "ontology/recall.ttl")


def load_combined_shapes() -> Graph:
    """Return the vendored Engram shapes merged with the Recall shapes."""
    return _load("vendor/engram-ontology/engram.shacl.ttl", "shapes/recall.shacl.ttl")


def validate_recall_graph(graph: Graph) -> ValidationResult:
    """Validate ``graph`` against the Engram and Recall shapes without changing it.

    The graph must contain the engrams, sources and tenants it refers to,
    because the shapes check their types.
    """
    conforms, report_graph, report_text = validate(
        graph,
        shacl_graph=load_combined_shapes(),
        ont_graph=load_combined_ontology(),
        inference="none",
    )
    return ValidationResult(conforms, report_graph, report_text)
