# ontology

Recall Memory vocabulary (OWL/RDF) and SHACL shapes for provenance-grounded agent memory.

Part of the [grounded-memory](https://github.com/grounded-memory) project. It extends the [Engram Ontology](https://github.com/Kairose-master/engram-ontology) v0.2.0.

When a source turns out to be wrong, outdated or withdrawn, every memory derived from it is in doubt. This extension records which source revision was recalled and why, which engrams were affected, and what reverification decided. "Recall" means withdrawal here, as in a product recall; looking a memory up is `eng:Retrieval`.

## Files

| Path | Content |
|---|---|
| `ontology/recall.ttl` | Recall vocabulary |
| `shapes/recall.shacl.ttl` | SHACL shapes for it |
| `examples/recall-lifecycle.ttl` | Valid example: source, engrams, recall, reverification, rejected claim |
| `examples/invalid-recall-missing-reason.ttl` | Invalid example: no `rec:recallReason` |
| `src/grounded_ontology/` | Python loading and validation |
| `vendor/engram-ontology/` | Pinned, unmodified upstream files |

## Vocabulary

Prefix `rec:` is `https://w3id.org/grounded-memory/recall#`. The IRI is **not registered at w3id.org yet**, so it does not resolve.

`rec:RecallEvent` and `rec:ReverificationTask` are both subclasses of `prov:Activity`.

| Property | Used on | Value | Required |
|---|---|---|---|
| `rec:recalledSource` | `rec:RecallEvent` | `prov:Entity` or `xsd:string` | yes |
| `rec:revisionHash` | `rec:RecallEvent` | `xsd:string` | yes |
| `rec:recallReason` | `rec:RecallEvent` | `xsd:string` | yes |
| `rec:triggeredAt` | `rec:RecallEvent` | `xsd:dateTime` | exactly one |
| `rec:affectedEngram` | `rec:RecallEvent` | `eng:Engram` | yes |
| `rec:idempotencyKey` | `rec:RecallEvent` | `xsd:string` | at most one |
| `rec:queuesReverification` | `rec:RecallEvent` | `rec:ReverificationTask` | no |
| `rec:verifiesEngram` | `rec:ReverificationTask` | `eng:Engram` | yes |
| `rec:recallStatus` | task or engram | `rec:RecallStatus` | exactly one on tasks, at most one elsewhere |
| `rec:resultingRejectedClaim` | any | `eng:RejectedClaim` | no |
| `rec:resultingMigration` | any | `eng:LazyMigration` | no |

Upstream v0.2.0 has no `eng:ConceptMigration` class. Its class for concept migrations is `eng:LazyMigration`, so `rec:resultingMigration` uses that.

| Status | Meaning |
|---|---|
| `rec:Active` | Not affected by any recall |
| `rec:Recalled` | Affected; reverification not queued yet |
| `rec:PendingReverification` | Reverification queued or running |
| `rec:ReverifiedActive` | Still supported, back in use |
| `rec:RejectedAfterRecall` | No longer supported |
| `rec:Superseded` | Replaced by a newer engram or task |

`rec:recallStatus` is separate from `eng:status`, which still takes only `eng:candidate`, `eng:active` or `eng:archived`. A rejected claim is a new node, because upstream declares `eng:RejectedClaim` disjoint with `eng:Engram`.

## Validation

```sh
pip install -e '.[test]'
```

```python
from rdflib import Graph
from grounded_ontology import validate_recall_graph

graph = Graph().parse("examples/recall-lifecycle.ttl")
result = validate_recall_graph(graph)
print(result.conforms)
print(result.report_text)
```

`validate_recall_graph` applies the Engram and Recall shapes together and does not change the graph. Include the engrams, sources and tenants that the graph refers to, because their types are checked. A graph with no recall data conforms trivially. `load_combined_ontology()` and `load_combined_shapes()` return the merged graphs.

SHACL checks a single snapshot. Idempotency-key uniqueness and status transition order are left to the store.

Run the tests with `pytest -q`.

## Upstream pin

`vendor/engram-ontology/UPSTREAM.json` records the repository, version `0.2.0`, commit and SHA-256 of each vendored file, and the tests check the hashes. Upstream has no `v0.2.0` tag, so the commit is the reference. To update, copy the files again and change the version, commit and hashes together.

The vendored ontology and shapes are by Kairose-master and contributors, licensed under [CC BY 4.0](vendor/engram-ontology/LICENSE-CC-BY-4.0.txt).

## License

Apache-2.0. See [LICENSE](LICENSE).
