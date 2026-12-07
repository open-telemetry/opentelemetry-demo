# Telemetry snapshot and diff tool

`internal/tools/telemetry_diff.py` captures a lightweight snapshot of the
telemetry a service emits at runtime and diffs two snapshots. It helps
reviewers spot telemetry regressions (missing spans, metrics, attributes)
when a service's OpenTelemetry configuration changes.

This compares **observed runtime telemetry** - it is not a replacement for
Weaver registry validation or the existing telemetry tests.

## Prerequisites

Start the demo with the observability stack:

```sh
docker compose -f compose.yaml -f compose.observability.yaml up
```

The tool queries three backends. All are configurable via environment
variables:

| Variable | Default | Notes |
| --- | --- | --- |
| `JAEGER_URL` | `http://localhost:16686` | Jaeger v3 API under `/jaeger/ui/api/v3/` |
| `PROMETHEUS_URL` | `http://localhost:9090` | Metrics API |
| `OPENSEARCH_URL` | `http://localhost:9200` | Logs index `otel-logs-*` |
| `OPENSEARCH_INDEX` | `otel-logs-*` | Index pattern |

Port publishing depends on your Compose setup: `JAEGER_UI_PORT`,
`PROMETHEUS_PORT` and the OpenSearch port may not be published to the host
by default. Either publish them or point the variables at reachable
endpoints (e.g. a running container's address).

## Capture a baseline

With the baseline service image running, generate traffic, then:

```sh
make telemetry-snapshot SERVICE=ad OUTPUT=ad-baseline.json
# or:
python internal/tools/telemetry_diff.py snapshot --service ad --output ad-baseline.json
```

## Capture a candidate

Manually switch the service image to the PR build, generate the same kind
of traffic, and capture again:

```sh
make telemetry-snapshot SERVICE=ad OUTPUT=ad-candidate.json
```

## Diff

```sh
make telemetry-diff BASELINE=ad-baseline.json CANDIDATE=ad-candidate.json
# or:
python internal/tools/telemetry_diff.py diff --baseline ad-baseline.json --candidate ad-candidate.json
```

Snapshot files written to the repository root as `*-baseline.json` and
`*-candidate.json` are covered by `.gitignore` and are not meant to be
committed.

The output labels differences as `REMOVED` (in baseline only), `ADDED`
(in candidate only) and `CHANGED` (same key, different value).

Exit codes: `0` no differences, `1` differences found, `2` invalid
snapshots or backend/processing errors.

## What is captured

- **Traces**: span names and resource attributes from Jaeger v3
  (`/jaeger/ui/api/v3/traces` and `/services/{svc}/processes`).
- **Metrics**: metric names from Prometheus where
  `job="opentelemetry-demo/<service>"` (the OTLP `service.name` maps to a
  namespace-qualified `job` label).
- **Logs**: log attribute keys and resource attribute keys from
  OpenSearch (`resource.service.name` field). Log bodies are never
  stored.

Per-instance values (`service.instance.id`, `process.pid`,
`telemetry.sdk.version`) are ignored during diffing.

## Limitations

- Telemetry is sampled; rare spans may not appear in either snapshot.
- The Jaeger lookback defaults to `1h`; capture both snapshots over
  similar windows.
- A backend returning no data for the requested service is an error, not
  an empty result - snapshots are never silently empty.
- Resource attributes are compared per span/metric context.
