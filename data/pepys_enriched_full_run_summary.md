# Diary Transformer — Run Summary

| Field | Value |
|---|---|
| Date | 2026-12-21 |
| Time | 23:24:04 |
| Version | 0.107.0 |

## Invocation

```
/Users/egs/repos/corpus_pepys-144/.venv/bin/diary-transformer transform data/pepys_clean.txt data/pepys_enriched_full.txt --topics-file config/pepys_only_topics.yaml --restart --batch-size 0
```

## Inputs & Outputs

| Parameter | Value |
|---|---|
| Input file | `data/pepys_clean.txt` |
| Output file | `data/pepys_enriched_full.txt` |

## Run Parameters

| Parameter | Value |
|---|---|
| Batch Size | `0` |
| Chunk Size | `512` |
| Max Chunks Per Entry | `0` |
| Chunking Strategy | `sentence_group` |
| Seed | `None` |

## Pipeline Statistics

| Metric | Value |
|---|---|
| Entries parsed | 3411 |
| Entries selected | 3411 |
| Entries generated | 9291 |
| Time range | 1660-01-01 → 1669-05-31 |
| Runtime | 276.0s |
