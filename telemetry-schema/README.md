# OpenTelemetry Demo Telemetry Schema

This directory contains the semantic conventions and telemetry schema for the
OpenTelemetry Demo application, defining all custom attributes and metrics used
across the demo services.

## Structure

The schema is organized into three directories:

- **`attributes/`** - Attribute definitions organized by business domain
  (ad, cart, exchange, feature flag, order, payment, product, recommendation,
  request, shipping, user)
- **`services/`** - Service-specific attribute references (one file per service)
- **`metrics/`** - Metric definitions (one file per service that produces
  metrics)

## Purpose

This schema provides a single source of truth for all custom telemetry in the
OpenTelemetry Demo application, ensuring naming consistency and enabling
validation of instrumentation code.

## Weaver Integration

The schema is validated by Weaver in CI via the `weaver-check` job in
`.github/workflows/checks.yml`. This ensures the schema is syntactically valid
and follows the Weaver v2 registry format.

### Telemetry Regression Detection

The Weaver live-check workflow (`.github/workflows/weaver-live-check.yml`) can
be triggered manually or on PRs that affect instrumentation. It validates that
the registry definitions match actual telemetry emissions.

This is informational and does not block merges - findings are reported for
reviewer awareness to distinguish intentional changes from regressions.

### Intended SDK Changes

When SDK behavior changes (e.g., the Java agent removing `process.command_line`),
update the corresponding service file in the same PR. The registry diff will show
reviewers the change was deliberate. Unintended changes appear as coverage findings.

### Running Weaver Locally

To validate the registry locally:

```bash
# Download Weaver v0.28.0 for your platform
# https://github.com/open-telemetry/weaver/releases/tag/v0.28.0

# Registry check
weaver registry check -r telemetry-schema

# Live check (requires running demo and OTLP collector)
weaver registry live-check \
  --otlp-grpc-address=localhost:4317 \
  --inactivity-timeout=60 \
  --format=ansi \
  --fail-on=none \
  -r telemetry-schema
```
