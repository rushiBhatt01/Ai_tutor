# Phase 7.6A.9 extended Qwen validation

**Verdict: FAIL.** The Parcel Dispatch enabled response failed required slide normalization. The intro requested a flowchart but supplied no nodes. The sequence stopped after five completion requests. The fourth unseen topic and the 12-scene batch were not run.

## Fixtures and evidence

The four topic inputs were saved before inference in [fixtures.json](../../temp/phase7_6a_9/fixtures.json). Temperature required the ordered array −4, 0, 2.5, 8 with index 1 highlighted. Warehouse required rows North and South, columns A and B, and values [2,0] and [−1,3.5]. Parcel Dispatch required receiving a document, processing a parcel and recording it in a table. Weather Station required a central station connected to a sensor, document and data store.

Reused the A.8 response handler and confirmed all six offline cases passed. The [isolated probe](../../temp/phase7_6a_9/probe.py) saved request bodies, raw responses and normalized results under [the evidence directory](../../temp/phase7_6a_9/). No authorization headers were stored. The actual Qwen request bodies specify low effort, temperature 0.2, max_tokens 3000 and the existing strict schema. The two GPT OSS disabled controls used 2400 tokens and low effort. No retries, live fallback, TTS, avatar or image retrieval calls occurred.

## Observations

| Topic | Enabled result | Disabled control | HTTP seconds enabled / disabled |
|---|---|---|---|
| Temperature | Correct array and index 1 highlight. 3/3 required slides normalized. | 3/3 normalized. | 0.755 / 0.559 |
| Warehouse | Correct 2×2 matrix, labels, signs and decimal. 3/3 normalized. | 3/3 normalized. | 1.071 / 0.633 |
| Parcel Dispatch | HTTP 200, finish stop, then required normalization failed because the intro had a flowchart hint with no diagram nodes. Local deterministic fallback resulted. | Not run after failure. | 1.028 / not run |
| Weather Station | Not run. | Not run. | — |

All five responses returned HTTP 200 and finish stop. Input/completion/reasoning tokens were 1614/751/606 for enabled Temperature, 761/365/154 for disabled Temperature, 1623/905/725 for enabled Warehouse, 770/532/300 for disabled Warehouse, and 1587/804/630 for enabled Parcel. Median HTTP time was 1.028 s among three enabled calls and 0.596 s among two disabled calls. This small sample does not establish generation-time parity.

The [array slide](../../temp/phase7_6a_9/0/True/images/seg_1.jpg) and [matrix slide](../../temp/phase7_6a_9/1/True/images/seg_1.jpg) were visually inspected. Their values, highlights and axes match the supplied facts, and instructional content clears the presenter region. Two of three attempted eligible scenes were enhanced. Both emitted semantic structures in the two normalized enabled batches were valid. The rejected Parcel batch contained an appropriate process selection but was not accepted or rendered.

Factual review found the disabled Warehouse summary added “Negative entry indicates deficit”, which was not supplied by the fixture. This is a baseline output issue and also fails the requested no-invented-claims condition. The Parcel intro likewise mentioned three stages not present in its own narration. The enabled array and matrix slides did not add unsupported numerical claims.

## Limitations

The live script saved HTTP time and local normalization time separately, plus renderer time for the two successful enabled batches. It did not capture full planner wall time including a real provider inside the production invocation. The requests used production-generated prompts and normalization but direct HTTP rather than the production provider client. Runtime assertion of every outgoing setting and a hard request counter were not implemented in this isolated script, which is an execution flaw. The configured body and each raw response are preserved for inspection. No strict E2E or performance conclusion is warranted.

Graphify check-update completed with the existing CLI/skill version warning. Targeted planner and validator queries were used. No production code or dependency changed. Both feature flags remain default-off. The required acceptance gates are not met. Do not advance to provider integration on this evidence.
