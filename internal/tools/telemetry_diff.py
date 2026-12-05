#!/usr/bin/env python3
# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0
"""Capture and diff runtime telemetry snapshots for a demo service.

Backends queried (all configurable via environment variables):
- Jaeger: JAEGER_URL, default http://localhost:16686 (v3 API under /jaeger/ui/api/v3/)
- Prometheus: PROMETHEUS_URL, default http://localhost:9090
- OpenSearch: OPENSEARCH_URL, default http://localhost:9200 (index otel-logs-*)

Snapshots contain only attribute names/values needed for regression
comparison: no log bodies, span payloads, or credentials.
"""

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

SCHEMA_VERSION = 1

# Per-instance values that legitimately differ between runs.
VOLATILE_ATTRIBUTES = frozenset({
    'service.instance.id',
    'process.pid',
    'telemetry.sdk.version',
})

JAEGER_URL = os.environ.get('JAEGER_URL', 'http://localhost:16686')
PROMETHEUS_URL = os.environ.get('PROMETHEUS_URL', 'http://localhost:9090')
OPENSEARCH_URL = os.environ.get('OPENSEARCH_URL', 'http://localhost:9200')
OPENSEARCH_INDEX = os.environ.get('OPENSEARCH_INDEX', 'otel-logs-*')
# Prometheus job label is "<service.namespace>/<service.name>".
PROMETHEUS_NAMESPACE = os.environ.get('PROMETHEUS_NAMESPACE',
    'opentelemetry-demo')


class BackendError(Exception):
    """Raised when a telemetry backend cannot be queried."""


def _get_json(url, timeout=15):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except Exception as exc:
        raise BackendError(f'GET {url} failed: {exc}') from exc


def _post_json(url, body, timeout=15):
    data = json.dumps(body).encode('utf-8')
    req = urllib.request.Request(
        url, data=data, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except Exception as exc:
        raise BackendError(f'POST {url} failed: {exc}') from exc


def _parse_lookback(lookback):
    """Parse '1h'/'30m'/'2d' durations into a timedelta."""
    units = {'s': 'seconds', 'm': 'minutes', 'h': 'hours', 'd': 'days'}
    value, unit = lookback[:-1], lookback[-1]
    if unit not in units or not value.isdigit():
        raise ValueError(f'invalid lookback: {lookback}')
    return timedelta(**{units[unit]: int(value)})


def _window(lookback):
    """Return (start, end) datetimes for the lookback window."""
    end = datetime.now(timezone.utc)
    return end - _parse_lookback(lookback), end


def _is_volatile(key):
    return key in VOLATILE_ATTRIBUTES


# ---------------------------------------------------------------------------
# Collection
# ---------------------------------------------------------------------------

def _otlp_attr_value(value):
    """Extract a scalar from an OTLP JSON attribute value object."""
    for k in ('stringValue', 'intValue', 'doubleValue', 'boolValue'):
        if k in value:
            return value[k]
    if 'arrayValue' in value or 'kvlistValue' in value:
        return json.dumps(value, sort_keys=True)
    return value


def _otlp_attrs(attributes):
    """Convert OTLP JSON attributes list to {key: value}."""
    result = {}
    for attr in attributes or []:
        key = attr.get('key')
        if key and not _is_volatile(key):
            result[key] = _otlp_attr_value(attr.get('value', {}))
    return result


def collect_traces(service, start, end, limit=100):
    """Return {span_name: {resource_attr: value}} from Jaeger v3.

    GET /jaeger/ui/api/v3/traces returns OTLP-shaped JSON:
    {"result": {"resourceSpans": [{"resource": {"attributes": [...]},
    "scopeSpans": [{"spans": [{"name": ...}]}]}]}}
    """
    params = urllib.parse.urlencode({
        'query.service_name': service,
        'query.start_time_min': start.strftime('%Y-%m-%dT%H:%M:%SZ'),
        'query.start_time_max': end.strftime('%Y-%m-%dT%H:%M:%SZ'),
        'query.num_traces': limit,
    })
    data = _get_json(f'{JAEGER_URL}/jaeger/ui/api/v3/traces?{params}')
    spans = {}
    for rs in data.get('result', {}).get('resourceSpans', []):
        resource = _otlp_attrs(rs.get('resource', {}).get('attributes'))
        for ss in rs.get('scopeSpans', []):
            for span in ss.get('spans', []):
                name = span.get('name', '<unknown>')
                spans.setdefault(name, dict(resource))
    return spans


def collect_metrics(service, start, end):
    """Return metric names emitted within the window.

    Prometheus /api/v1/series with start/end returns only series active in
    the window, avoiding stale historical series metadata.
    """
    selector = urllib.parse.quote(
        '{job="' + PROMETHEUS_NAMESPACE + '/' + service + '"}')
    params = urllib.parse.urlencode({
        'match[]': selector,
        'start': start.timestamp(),
        'end': end.timestamp(),
    })
    data = _get_json(f'{PROMETHEUS_URL}/api/v1/series?{params}')
    if data.get('status') != 'success':
        raise BackendError(f'Prometheus query failed: {data}')
    names = set()
    for series in data.get('data', []):
        name = series.get('__name__')
        if name:
            names.add(name)
    return sorted(names)


def collect_logs(service, start, end, size=200):
    """Return {attribute_key: set(resource_attr_keys)} from OpenSearch.

    Filters on @timestamp within the lookback window, newest first, and
    uses an exact term match on resource.service.name.keyword.
    """
    query = {
        'size': size,
        'sort': [{'@timestamp': {'order': 'desc'}}],
        'query': {
            'bool': {
                'filter': [
                    {'term': {'resource.service.name.keyword': service}},
                    {'range': {
                        '@timestamp': {
                            'gte': start.isoformat(),
                            'lte': end.isoformat(),
                        },
                    }},
                ],
            },
        },
        '_source': [
            'attributes',
            'resource.service.name',
            'resource.attributes',
        ],
    }
    data = _post_json(f'{OPENSEARCH_URL}/{OPENSEARCH_INDEX}/_search', query)
    attr_keys = {}
    for hit in data.get('hits', {}).get('hits', []):
        src = hit.get('_source', {})
        attrs = src.get('attributes', {})
        resource = src.get('resource', {})
        resource_attrs = resource.get('attributes', resource)
        for key in attrs:
            attr_keys.setdefault(key, set()).update(resource_attrs.keys())
    return {k: sorted(v) for k, v in sorted(attr_keys.items())}


# ---------------------------------------------------------------------------
# Snapshot
# ---------------------------------------------------------------------------

def build_snapshot(service, lookback='1h'):
    start, end = _window(lookback)
    telemetry = {
        'traces': collect_traces(service, start, end),
        'metrics': collect_metrics(service, start, end),
        'logs': collect_logs(service, start, end),
    }
    # A service emitting no telemetry at all is almost certainly a typo or
    # a service that is not running; empty individual signals are fine.
    if not any(telemetry.values()):
        raise BackendError(
            f'No telemetry found for service {service!r} in any backend')
    return {
        'schema_version': SCHEMA_VERSION,
        'service': service,
        'captured_at': end.isoformat(),
        'lookback': lookback,
        'telemetry': telemetry,
    }


# ---------------------------------------------------------------------------
# Diff
# ---------------------------------------------------------------------------

def _diff_attrs(baseline, candidate):
    """Diff two {key: value} dicts, ignoring volatile keys."""
    removed, added, changed = {}, {}, {}
    for key, value in baseline.items():
        if _is_volatile(key):
            continue
        if key not in candidate:
            removed[key] = value
        elif candidate[key] != value:
            changed[key] = {'baseline': value, 'candidate': candidate[key]}
    for key, value in candidate.items():
        if not _is_volatile(key) and key not in baseline:
            added[key] = value
    return removed, added, changed


def diff_snapshots(baseline, candidate):
    """Compare two snapshot dicts and return a structured diff."""
    if baseline.get('schema_version') != SCHEMA_VERSION or \
            candidate.get('schema_version') != SCHEMA_VERSION:
        raise ValueError(
            f'Unsupported snapshot schema: expected {SCHEMA_VERSION}, got '
            f'{baseline.get("schema_version")}/{candidate.get("schema_version")}')

    bsvc, csvc = baseline.get('service'), candidate.get('service')
    if bsvc != csvc:
        raise ValueError(f'Snapshot service mismatch: {bsvc!r} vs {csvc!r}')

    bt = baseline.get('telemetry', {})
    ct = candidate.get('telemetry', {})
    result = {'service': bsvc, 'traces': {}, 'metrics': {}, 'logs': {}}

    b_traces, c_traces = bt.get('traces', {}), ct.get('traces', {})
    # Span names: added/removed reported once, without per-attribute noise.
    b_names, c_names = set(b_traces), set(c_traces)
    removed_names = b_names - c_names
    added_names = c_names - b_names

    # Resource attribute diffs only for spans present in both snapshots.
    for name in sorted(b_names & c_names):
        removed, added, changed = _diff_attrs(b_traces[name], c_traces[name])
        if removed or added or changed:
            result['traces'][name] = {
                'removed': removed, 'added': added, 'changed': changed}
    if removed_names or added_names:
        result['traces']['<span-names>'] = {
            'removed': sorted(removed_names),
            'added': sorted(added_names),
        }

    b_metrics, c_metrics = set(bt.get('metrics', [])), set(ct.get('metrics', []))
    result['metrics'] = {
        'removed': sorted(b_metrics - c_metrics),
        'added': sorted(c_metrics - b_metrics),
    }

    b_logs, c_logs = bt.get('logs', {}), ct.get('logs', {})
    result['logs'] = {
        'removed': sorted(set(b_logs) - set(c_logs)),
        'added': sorted(set(c_logs) - set(b_logs)),
    }
    return result


def _is_empty(result):
    """Pure predicate: True when the diff contains no differences."""
    traces = result.get('traces', {})
    for name, diff in traces.items():
        if diff.get('removed') or diff.get('added') or diff.get('changed'):
            return False
    if result.get('metrics', {}).get('removed') or \
            result.get('metrics', {}).get('added'):
        return False
    if result.get('logs', {}).get('removed') or \
            result.get('logs', {}).get('added'):
        return False
    return True


def format_diff(result):
    lines = [f'Telemetry diff for service: {result["service"]}']
    traces = dict(result.get('traces', {}))
    span_names = traces.pop('<span-names>', {})

    if span_names.get('removed') or span_names.get('added'):
        lines.append('Spans:')
        for name in span_names.get('removed', []):
            lines.append(f'  REMOVED span: {name}')
        for name in span_names.get('added', []):
            lines.append(f'  ADDED   span: {name}')

    for name, diff in traces.items():
        lines.append(f'Span "{name}" resource attributes:')
        for key, value in diff.get('removed', {}).items():
            lines.append(f'  REMOVED {key}={value}')
        for key, value in diff.get('added', {}).items():
            lines.append(f'  ADDED   {key}={value}')
        for key, pair in diff.get('changed', {}).items():
            lines.append(f'  CHANGED {key}: {pair["baseline"]!r} -> {pair["candidate"]!r}')

    metrics = result.get('metrics', {})
    if metrics.get('removed') or metrics.get('added'):
        lines.append('Metrics:')
        for name in metrics.get('removed', []):
            lines.append(f'  REMOVED metric: {name}')
        for name in metrics.get('added', []):
            lines.append(f'  ADDED   metric: {name}')

    logs = result.get('logs', {})
    if logs.get('removed') or logs.get('added'):
        lines.append('Log attribute keys:')
        for key in logs.get('removed', []):
            lines.append(f'  REMOVED log attr: {key}')
        for key in logs.get('added', []):
            lines.append(f'  ADDED   log attr: {key}')

    if _is_empty(result):
        lines.append('No differences detected.')
    return '\n'.join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def cmd_snapshot(args):
    snapshot = build_snapshot(args.service, args.lookback)
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(snapshot, f, indent=2, sort_keys=True)
        print(f'Snapshot written to {args.output}')
    else:
        print(json.dumps(snapshot, indent=2, sort_keys=True))


def cmd_diff(args):
    try:
        with open(args.baseline) as f:
            baseline = json.load(f)
        with open(args.candidate) as f:
            candidate = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        print(f'error: cannot read snapshot: {exc}', file=sys.stderr)
        return 2
    try:
        result = diff_snapshots(baseline, candidate)
    except ValueError as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2
    print(format_diff(result))
    return 0 if _is_empty(result) else 1


def main(argv=None):
    parser = argparse.ArgumentParser(
        description='Capture and diff runtime telemetry snapshots.')
    sub = parser.add_subparsers(dest='command', required=True)

    snap = sub.add_parser('snapshot', help='capture telemetry for a service')
    snap.add_argument('--service', required=True, help='service name (e.g. ad)')
    snap.add_argument('--lookback', default='1h',
        help='time window for all backends (e.g. 1h, 30m)')
    snap.add_argument('--output', '-o', help='output JSON file')
    snap.set_defaults(func=cmd_snapshot)

    diff = sub.add_parser('diff', help='compare two snapshots')
    diff.add_argument('--baseline', required=True)
    diff.add_argument('--candidate', required=True)
    diff.set_defaults(func=cmd_diff)

    args = parser.parse_args(argv)
    try:
        return args.func(args) or 0
    except BackendError as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
