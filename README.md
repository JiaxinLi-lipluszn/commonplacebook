# Commonplacebook

This is a minimal implementation of the `MEMORY_VISION.md` architecture.
It is the collective, claim-first commonplace book for CoEducation.

It is deliberately claim-first:

```text
Claim
  -> evidence items
  -> validation records
  -> member states
  -> projections
  -> watcher actions
```

Documents, transcripts, embeddings, graph indexes, and vector stores are source
or derived layers. They are not the canonical unit of group knowledge.

## What This Implements

- SQLite-backed durable records.
- Claim-first public/group knowledge.
- Policy fields for owner, subject, audience, purpose, consent, transforms,
  retention, revocation, and audit visibility.
- Shareable projection records with redaction and downstream-use policy.
- Trust state with source-aware base weights.
- Cross-validation records with model/context/prompt/retrieval isolation.
- Per-member ingestion, understanding, alignment, and tracking state.
- Knowledge watcher routing for verification and alignment work.

## What This Does Not Implement Yet

- Slack integration.
- Network web search.
- Vector or graph indexes.
- Private copilot prompting.
- Automatic expert routing.

Those should consume this repo as the policy and fact source, not replace it.

## Quick Start

From this folder:

```bash
python3 -m commonplacebook.cli init ./memory.db
python3 -m commonplacebook.cli add-claim ./memory.db \
  --claim-id K1 \
  --statement "Attention layers can attend to all positions in the sequence." \
  --scope "Transformer paper reading group" \
  --audience seminar:S1
python3 -m commonplacebook.cli add-evidence ./memory.db \
  --claim-id K1 \
  --source-type web_evidence \
  --source-ref "paper:1706.03762" \
  --adjusted-weight 1.8
python3 -m commonplacebook.cli watcher ./memory.db
```

Run tests:

```bash
python3 -m unittest discover -s tests
```

## Design Rule

The repo should never give an agent all private memory and ask it not to leak.
Policy filtering happens before context assembly.
