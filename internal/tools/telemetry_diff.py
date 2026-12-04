#!/usr/bin/env python3
# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0
"""Capture and diff runtime telemetry snapshots for a demo service.

Backends queried (all configurable via environment variables or CLI flags):
  Jaeger      JAEGER_URL      default http://localhost:16686
  Prometheus  PROMETHEUS_URL  default http://localhost:9090
  OpenSearch  OPENSEARCH_URL  default http://localhost:9200

Snapshots contain only attribute names/values needed for regression
comparison: no log bodies, span payloads, or credentials.
"""

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone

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
# OpenSearch index pattern used by the collector's logs pipeline.
OPENSEARCH_INDEX = os.environ.get('OPENSEARCH_INDEX', 'otel-logs-*')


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


# ---------------------------------------------------------------------------
# Collection
# ---------------------------------------------------------------------------

def _jaeger_processes(service):
    """Return {process_id: {attr: value}} of resource attributes.

    Jaeger stores resource attributes on the process object, not on spans.
    GET /api/processes?service=X returns
    {"data": {"<svc>": [{"processID": ..., "tags": [{"key","type","value"}]}]}}
    """
    params = urllib.parse.urlencode({'service': service, 'limit': 1000})
    data = _get_json(f'{JAEGER_URL}/api/processes?{params}')
    processes = {}
    for service_procs in data.get('data', {}).values():
        for proc in service_procs:
            pid = proc.get('processID', '')
            processes[pid] = {
                t['key']: t.get('value')
                for t in proc.get('tags', [])
                if not _is_volatile(t['key'])
            }
    return processes


def collect_traces(service, lookback='1h', limit=100):
    """Return {span_name: {resource_attr: value}} from Jaeger."""
    params = urllib.parse.urlencode({
        'service': service,
        'lookback': lookback,
        'limit': limit,
    })
    data = _get_json(f'{JAEGER_URL}/api/traces?{params}')
    processes = _jaeger_processes(service)
    spans = {}
    for trace in data.get('data', []):
        for span in trace.get('spans', []):
            resource = processes.get(span.get('processID', ''), {})
            name = span.get('operationName', '<unknown>')
            # Merge attributes observed on the span itself (span-level tags
            # are not resource attributes but are still useful signal).
            merged = dict(resource)
            spans.setdefault(name, merged)
    return spans


def collect_metrics(service, lookback=None):
    """Return metric names scraped by Prometheus for the service.

    The collector's OTLP metrics endpoint maps the OTel ``service.name``
    resource attribute to the Prometheus ``job`` label.
    """
    selector = urllib.parse.quote(f'{{job="{service}"}}')
    data = _get_json(
        f'{PROMETHEUS_URL}/api/v1/label/__name__/values?match[]={selector}')
    if data.get('status') != 'success':
        raise BackendError(f'Prometheus query failed: {data}')
    return sorted(data.get('data', []))


def collect_logs(service, size=200):
    """Return {attribute_key: set(resource_attr_keys)} from OpenSearch."""
    query = {
        'size': size,
        'query': {'match': {'resource.attributes.service.name': service}},
        '_source': [
            'attributes',
            'resource.attributes',
            'dropped_attributes_count',
        ],
    }
    data = _post_json(f'{OPENSEARCH_URL}/{OPENSEARCH_INDEX}/_search', query)
    hits = data.get('hits', {}).get('hits', [])
    if not hits:
        return {}
    attr_keys = {}
    for hit in hits:
        src = hit.get('_source', {})
        attrs = src.get('attributes', {})
        resource = src.get('resource', {}).get('attributes', {})
        for key in attrs:
            attr_keys.setdefault(key, set()).update(resource.keys())
    return {k: sorted(v) for k, v in sorted(attr_keys.items())}


# ---------------------------------------------------------------------------
# Snapshot
# ---------------------------------------------------------------------------

def build_snapshot(service, lookback='1h'):
    return {
        'schema_version': SCHEMA_VERSION,
        'service': service,
        'captured_at': datetime.now(timezone.utc).isoformat(),
        'telemetry': {
            'traces': collect_traces(service, lookback),
            'metrics': collect_metrics(service),
            'logs': collect_logs(service),
        },
    }


# ---------------------------------------------------------------------------
# Diff
# ---------------------------------------------------------------------------

def _is_volatile(key):
    return key in VOLATILE_ATTRIBUTES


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
        raise ValueError(
            f'Snapshot service mismatch: {bsvc!r} vs {csvc!r}')

    bt = baseline.get('telemetry', {})
    ct = candidate.get('telemetry', {})
    result = {'service': bsvc, 'traces': {}, 'metrics': {}, 'logs': {}}

    # Resource attributes per span operation.
    for name in sorted(set(bt.get('traces', {})) | set(ct.get('traces', {}))):
        b_attrs = bt.get('traces', {}).get(name, {})
        c_attrs = ct.get('traces', {}).get(name, {})
        removed, added, changed = _diff_attrs(b_attrs, c_attrs)
        if removed or added or changed:
            result['traces'][name] = {
                'removed': removed, 'added': added, 'changed': changed}

    # Span names.
    b_names, c_names = set(bt.get('traces', {})), set(ct.get('traces', {}))
    result['traces']['<span-names>'] = {
        'removed': sorted(b_names - c_names),
        'added': sorted(c_names - b_names),
    } if (b_names - c_names or c_names - b_names) else {}

    # Metrics: names only.
    b_metrics, c_metrics = set(bt.get('metrics', [])), set(ct.get('metrics', []))
    result['metrics'] = {
        'removed': sorted(b_metrics - c_metrics),
        'added': sorted(c_metrics - b_metrics),
    }

    # Logs: attribute keys.
    b_logs, c_logs = bt.get('logs', {}), ct.get('logs', {})
    result['logs'] = {
        'removed': sorted(set(b_logs) - set(c_logs)),
        'added': sorted(set(c_logs) - set(b_logs)),
    }

    # Resource attributes captured at top level are compared per telemetry
    # type where available; volatile keys are filtered by _diff_attrs.
    return result


def _is_empty(result):
    traces = result.get('traces', {})
    span_names = traces.pop('<span-names>', {}) if '<span-names>' in traces else {}
    return not any(traces.values()) and not span_names.get('removed') \
        and not span_names.get('added') and not result.get('metrics', {}).get('removed') \
        and not result.get('metrics', {}).get('added') \
        and not result.get('logs', {}).get('removed') \
        and not result.get('logs', {}).get('added')


def format_diff(result):
    lines = [f'Telemetry diff for service: {result["service"]}']
    empty = _is_empty(result)
    traces = result.get('traces', {})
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

    if empty:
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
    snap.add_argument('--lookback', default='1h', help='Jaeger lookback window')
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
