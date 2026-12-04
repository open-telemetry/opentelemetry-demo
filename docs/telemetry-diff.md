# Telemetry snapshot and diff tool

`internal/tools/telemetry_diff.py` captures a lightweight snapshot of the
telemetry a service emits at runtime and diffs two snapshots. It helps
reviewers spot telemetry regressions (missing spans, metrics, attributes)
when a service's OpenTelemetry configuration changes.

This compares **observed runtime telemetry** — it is not a replacement for
Weaver registry validation or the existing telemetry tests.

## Prerequisites

Start the demo with the observability stack so Jaeger, Prometheus and
OpenSearch are running:

```sh
docker compose -f compose.yaml -f compose.observability.yaml up
```

Backend endpoints default to `localhost` ports 16686 (Jaeger), 9090
(Prometheus) and 9200 (OpenSearch). Override with `JAEGER_URL`,
`PROMETHEUS_URL`, `OPENSEARCH_URL` and `OPENSEARCH_INDEX` if needed.

## Capture a baseline

With the baseline service image running, generate some traffic, then:

```sh
make telemetry-snapshot SERVICE=ad OUTPUT=ad-baseline.json
# or directly:
python internal/tools/telemetry_diff.py snapshot --service ad --output ad-baseline.json
```

## Capture a candidate

Manually switch the service image to the PR build, generate the same kind of
traffic, and capture again:

```sh
make telemetry-snapshot SERVICE=ad OUTPUT=ad-candidate.json
```

## Diff

```sh
make telemetry-diff BASELINE=ad-baseline.json CANDIDATE=ad-candidate.json
# or:
python internal/tools/telemetry_diff.py diff --baseline ad-baseline.json --candidate ad-candidate.json
```

The output labels differences as `REMOVED` (in baseline only), `ADDED`
(in candidate only) and `CHANGED` (same key, different value). The command
exits non-zero when differences are found.

## What is captured

- **Traces**: span names and their resource attributes (from Jaeger).
- **Metrics**: metric names reported by Prometheus for the service.
- **Logs**: log attribute keys and associated resource attribute keys
  (from OpenSearch). Log bodies are never stored.

Per-instance values (`service.instance.id`, `process.pid`,
`telemetry.sdk.version`) are ignored during diffing.

## Limitations

- Telemetry is sampled; short-lived or rare spans may not appear in either
  snapshot. Use a representative traffic window.
- Query windows matter: the Jaeger lookback defaults to `1h`. Capture both
  snapshots over similar time windows.
- Resource attributes are compared per span/metric context, not globally.
- An unavailable backend is an error, not an empty result.
