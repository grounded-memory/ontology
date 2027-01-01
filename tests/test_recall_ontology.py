import hashlib
import json
from pathlib import Path

import pytest
from rdflib import OWL, PROV, RDF, RDFS, SH, XSD, Graph, Literal, Namespace, URIRef

from grounded_ontology import (
    ENG,
    REC,
    load_combined_ontology,
    load_combined_shapes,
    validate_recall_graph,
)

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "vendor" / "engram-ontology"
EX = Namespace("https://w3id.org/grounded-memory/recall/examples/lifecycle#")
STATUSES = {
    REC.Active, REC.Recalled, REC.PendingReverification,
    REC.ReverifiedActive, REC.RejectedAfterRecall, REC.Superseded,
}


def parse(path):
    return Graph().parse(ROOT / path, format="turtle")


@pytest.fixture
def lifecycle():
    return parse("examples/recall-lifecycle.ttl")


def failures(graph):
    """Return the (focus node, path) pairs that violate a shape."""
    result = validate_recall_graph(graph)
    report = result.report_graph
    found = {
        (report.value(r, SH.focusNode), report.value(r, SH.resultPath))
        for r in report.subjects(RDF.type, SH.ValidationResult)
    }
    assert result.conforms == (not found), result.report_text
    return found


def test_vendored_files_match_pin():
    upstream = json.loads((VENDOR / "UPSTREAM.json").read_text())
    assert upstream["repository"] == "Kairose-master/engram-ontology"
    assert upstream["version"] == "0.2.0"
    assert len(upstream["commit"]) == 40
    assert set(upstream["files"]) == {"engram.ttl", "engram.shacl.ttl", "LICENSE-CC-BY-4.0.txt"}
    for name, entry in upstream["files"].items():
        assert hashlib.sha256((VENDOR / name).read_bytes()).hexdigest() == entry["sha256"]
    engram = Graph().parse(VENDOR / "engram.ttl")
    assert engram.value(URIRef(str(ENG)), OWL.versionInfo) == Literal("0.2.0")


def test_combined_ontology_defines_recall_vocabulary():
    graph = load_combined_ontology()
    assert (ENG.Engram, RDF.type, OWL.Class) in graph
    for cls in (REC.RecallEvent, REC.ReverificationTask):
        assert (cls, RDFS.subClassOf, PROV.Activity) in graph
    assert set(graph.subjects(RDF.type, REC.RecallStatus)) == STATUSES


@pytest.mark.parametrize("name, domain, range_", [
    ("recalledSource", REC.RecallEvent, None),
    ("revisionHash", REC.RecallEvent, XSD.string),
    ("recallReason", REC.RecallEvent, XSD.string),
    ("triggeredAt", REC.RecallEvent, XSD.dateTime),
    ("affectedEngram", REC.RecallEvent, ENG.Engram),
    ("recallStatus", None, REC.RecallStatus),
    ("idempotencyKey", REC.RecallEvent, XSD.string),
    ("queuesReverification", REC.RecallEvent, REC.ReverificationTask),
    ("verifiesEngram", REC.ReverificationTask, ENG.Engram),
    ("resultingRejectedClaim", None, ENG.RejectedClaim),
    ("resultingMigration", None, ENG.LazyMigration),
])
def test_property_domains_and_ranges(name, domain, range_):
    graph = load_combined_ontology()
    assert graph.value(REC[name], RDFS.domain) == domain
    assert graph.value(REC[name], RDFS.range) == range_


@pytest.mark.parametrize("path", [
    "ontology/recall.ttl", "shapes/recall.shacl.ttl",
    "examples/recall-lifecycle.ttl", "examples/invalid-recall-missing-reason.ttl",
])
def test_only_defined_terms_are_used(path):
    defined = set(load_combined_ontology().subjects()) | set(load_combined_shapes().subjects())
    used = {
        term for triple in parse(path) for term in triple
        if isinstance(term, URIRef) and term.startswith((str(ENG), str(REC)))
    }
    assert used <= defined


def test_lifecycle_example_conforms(lifecycle):
    size = len(lifecycle)
    result = validate_recall_graph(lifecycle)
    assert result.conforms, result.report_text
    assert len(lifecycle) == size


def test_lifecycle_hash_and_affected_engrams_are_consistent(lifecycle):
    source = lifecycle.value(EX["policy-recall"], REC.recalledSource)
    digest = hashlib.sha256(str(lifecycle.value(source, ENG.content)).encode()).hexdigest()
    assert str(lifecycle.value(EX["policy-recall"], REC.revisionHash)) == f"sha256:{digest}"
    derived = {
        s for s in lifecycle.subjects(PROV.wasDerivedFrom, source)
        if (s, RDF.type, ENG.Engram) in lifecycle
    }
    assert set(lifecycle.objects(EX["policy-recall"], REC.affectedEngram)) == derived


def test_missing_reason_example_fails_only_for_reason():
    found = failures(parse("examples/invalid-recall-missing-reason.ttl"))
    assert {path for _, path in found} == {REC.recallReason}


@pytest.mark.parametrize("node, path", [
    ("policy-recall", REC.recalledSource),
    ("policy-recall", REC.revisionHash),
    ("policy-recall", REC.recallReason),
    ("policy-recall", REC.triggeredAt),
    ("policy-recall", REC.affectedEngram),
    ("verify-gift-card", REC.verifiesEngram),
    ("verify-gift-card", REC.recallStatus),
])
def test_required_properties(lifecycle, node, path):
    lifecycle.remove((EX[node], path, None))
    assert failures(lifecycle) == {(EX[node], path)}


@pytest.mark.parametrize("node", ["verify-gift-card", "gift-card-memory"])
@pytest.mark.parametrize("status", [REC.Unknown, ENG.active, Literal("Active")])
def test_invalid_status_is_rejected(lifecycle, node, status):
    lifecycle.set((EX[node], REC.recallStatus, status))
    assert failures(lifecycle) == {(EX[node], REC.recallStatus)}


@pytest.mark.parametrize("status", sorted(STATUSES))
def test_every_defined_status_is_accepted(lifecycle, status):
    lifecycle.set((EX["verify-gift-card"], REC.recallStatus, status))
    assert not failures(lifecycle)


def test_conflicting_statuses_are_rejected(lifecycle):
    lifecycle.add((EX["verify-gift-card"], REC.recallStatus, REC.Recalled))
    assert failures(lifecycle) == {(EX["verify-gift-card"], REC.recallStatus)}


@pytest.mark.parametrize("value", [
    Literal("2026-12-01T09:00:00Z"),
    Literal("not a date", datatype=XSD.dateTime),
])
def test_trigger_time_must_be_a_datetime(lifecycle, value):
    lifecycle.set((EX["policy-recall"], REC.triggeredAt, value))
    assert failures(lifecycle) == {(EX["policy-recall"], REC.triggeredAt)}


def test_recalled_source_may_be_a_string_but_not_an_untyped_node(lifecycle):
    lifecycle.set((EX["policy-recall"], REC.recalledSource, Literal("policy.pdf")))
    assert not failures(lifecycle)
    lifecycle.set((EX["policy-recall"], REC.recalledSource, EX.unknown))
    assert failures(lifecycle) == {(EX["policy-recall"], REC.recalledSource)}


def test_resulting_rejected_claim_must_be_a_rejected_claim(lifecycle):
    task = EX["verify-refund-window"]
    lifecycle.set((task, REC.resultingRejectedClaim, EX["refund-window-memory"]))
    assert failures(lifecycle) == {(task, REC.resultingRejectedClaim)}


def test_engram_shapes_still_apply(lifecycle):
    lifecycle.remove((EX["refund-window-memory"], PROV.wasDerivedFrom, None))
    assert failures(lifecycle) == {(EX["refund-window-memory"], PROV.wasDerivedFrom)}
