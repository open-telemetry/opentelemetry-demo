# Weaver live-check

Validates that the telemetry emitted by the running demo matches the
expectations declared in `telemetry-schema/` (the Weaver registry,
`definition/2`), using Weaver's native
[`registry live-check`](https://github.com/open-telemetry/weaver) in OTLP mode.

This runs inside the existing **Telemetry Tests** workflow
(`.github/workflows/run-telemetry-tests.yml`): while the demo is up and the
telemetry tests exercise it, the collector exports a copy of live telemetry
to a Weaver OTLP receiver. When the demo shuts down, Weaver emits a report
after a bounded inactivity period.

## How it fits together

- `weaver.toml` - live-check configuration: service matchers, registry
  coverage scope, and `fail_on = "none"` so findings are informational.
- `run-live-check.sh` - orchestration used by the workflow. It points the
  collector's extras layer at the Weaver exporter config, waits for the
  compose network, runs `weaver registry live-check` in a container, prints
  the report, and fails only if Weaver itself exits non-zero (startup,
  configuration, or ingest errors - never on findings).
- `../../src/otel-collector/otelcol-config-weaver.yml` - collector layer that
  adds an `otlp_http/weaver` exporter to the traces, metrics, and logs
  pipelines. Selected by setting
  `OTEL_COLLECTOR_CONFIG_EXTRAS=./src/otel-collector/otelcol-config-weaver.yml`
  in `.env.override`; it repeats the observability exporters because the
  collector replaces pipeline arrays rather than merging them.

## Matchers and coverage

Spans and resources carry no signal name, so `[[live-check.matchers]]` entries
pair samples whose resource `service.name` matches a demo service with the
corresponding `service.*` attribute group from `telemetry-schema/services/`.
That is what makes the `demo.ad.*` attribute definitions apply to `ad`
telemetry - including `demo.ad.category`, which is set as a span attribute by
`AdService.getAdsByCategory`.

`[live-check.coverage]` scopes `registry_coverage` to `demo.ad.*` and reports
which of those names never arrived at all. Per-span missing attributes are
covered by `match.ad.category.span`, a strict matcher on the
`getAdsByCategory` span (where `demo.ad.category` is actually set): if the
span loses the attribute, the report says
`Recommended attribute 'demo.ad.category' is not present`. A dedicated
`service.ad.get_ads_by_category` attribute group in
`telemetry-schema/services/ad.yaml` defines what that span is expected to
carry.

## Running locally

```bash
# Terminal 1: start the demo (minimal is enough)
make start-minimal

# Terminal 2: run the check against the live stack
docker run --rm --network opentelemetry-demo \
  -v "$PWD/telemetry-schema:/registry:ro" \
  -v "$PWD/test/weaver-live-check/weaver.toml:/weaver.toml:ro" \
  otel/weaver:v0.29.0 \
  --config /weaver.toml registry live-check \
    --v2 -r /registry --input-source=otlp \
    --fail-on=none --search-all-attributes --format ansi

# Drive some traffic (e.g. use the frontend or load generator), then stop the
# demo; Weaver prints its report after the inactivity timeout.
```

To have the collector forward telemetry to Weaver locally, add
`OTEL_COLLECTOR_CONFIG_EXTRAS=./src/otel-collector/otelcol-config-weaver.yml`
to `.env.override` before `make start-minimal`, and run Weaver as `weaver`
(`--name weaver`) on the `opentelemetry-demo` network so the exporter can
resolve it.
