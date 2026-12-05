#!/usr/bin/env python3
# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, os.path.dirname(__file__))
import telemetry_diff as td

START = datetime(2026, 12, 5, 8, 0, 0, tzinfo=timezone.utc)
END = datetime(2026, 12, 5, 9, 0, 0, tzinfo=timezone.utc)


def _snapshot(service='ad', traces=None, metrics=None, logs=None):
    return {
        'schema_version': td.SCHEMA_VERSION,
        'service': service,
        'captured_at': '2026-12-05T09:00:00+00:00',
        'telemetry': {
            'traces': traces if traces is not None else {},
            'metrics': metrics or [],
            'logs': logs if logs is not None else {},
        },
    }


class TestDiff(unittest.TestCase):
    def test_no_differences(self):
        snap = _snapshot(traces={'op': {'service.name': 'ad'}})
        result = td.diff_snapshots(snap, _snapshot(traces={'op': {'service.name': 'ad'}}))
        self.assertTrue(td._is_empty(result))
        self.assertIn('No differences', td.format_diff(result))

    def test_resource_attr_removed_added_changed(self):
        base = _snapshot(traces={'op': {'a': '1', 'b': '2', 'c': '3'}})
        cand = _snapshot(traces={'op': {'a': '1', 'b': 'X', 'd': '4'}})
        diff = td.diff_snapshots(base, cand)['traces']['op']
        self.assertEqual(diff['removed'], {'c': '3'})
        self.assertEqual(diff['added'], {'d': '4'})
        self.assertEqual(diff['changed']['b'], {'baseline': '2', 'candidate': 'X'})

    def test_volatile_attributes_ignored(self):
        base = _snapshot(traces={'op': {'service.instance.id': 'p1', 'x': '1'}})
        cand = _snapshot(traces={'op': {'service.instance.id': 'p2', 'x': '1'}})
        self.assertTrue(td._is_empty(td.diff_snapshots(base, cand)))

    def test_removed_span_reported_once(self):
        base = _snapshot(traces={'gone': {'a': '1', 'b': '2'}})
        cand = _snapshot(traces={})
        result = td.diff_snapshots(base, cand)
        out = td.format_diff(result)
        self.assertIn('REMOVED span: gone', out)
        # No per-attribute noise for the removed span.
        self.assertNotIn('REMOVED a', out)
        self.assertNotIn('REMOVED b', out)
        # And the diff has no attr entries for it.
        self.assertNotIn('gone', {k for k in result['traces'] if k != '<span-names>'})

    def test_surviving_span_attr_change_still_reported(self):
        base = _snapshot(traces={'op': {'a': '1'}})
        cand = _snapshot(traces={'op': {'a': '2'}})
        out = td.format_diff(td.diff_snapshots(base, cand))
        self.assertIn("CHANGED a: '1' -> '2'", out)

    def test_only_added_span_is_not_empty(self):
        result = td.diff_snapshots(_snapshot(traces={}), _snapshot(traces={'a': {}}))
        self.assertFalse(td._is_empty(result))
        self.assertIn('ADDED   span: a', td.format_diff(result))

    def test_metrics_and_logs_diffs(self):
        base = _snapshot(metrics=['m1', 'm2'], logs={'k1': [], 'k2': []})
        cand = _snapshot(metrics=['m2', 'm3'], logs={'k2': [], 'k3': []})
        r = td.diff_snapshots(base, cand)
        self.assertEqual(r['metrics']['removed'], ['m1'])
        self.assertEqual(r['metrics']['added'], ['m3'])
        self.assertEqual(r['logs']['removed'], ['k1'])
        self.assertEqual(r['logs']['added'], ['k3'])

    def test_schema_and_service_mismatch(self):
        bad = _snapshot()
        bad['schema_version'] = 999
        with self.assertRaises(ValueError):
            td.diff_snapshots(_snapshot(), bad)
        with self.assertRaises(ValueError):
            td.diff_snapshots(_snapshot('ad'), _snapshot('cart'))

    def test_cli_exit_codes(self):
        same = _snapshot(traces={'op': {'a': '1'}})
        diff = _snapshot(traces={'op': {'a': '2'}})
        with tempfile.TemporaryDirectory() as d:
            bp = os.path.join(d, 'b.json')
            cp = os.path.join(d, 'c.json')
            dp = os.path.join(d, 'd.json')
            for path, snap in ((bp, same), (cp, same), (dp, diff)):
                with open(path, 'w') as f:
                    json.dump(snap, f)
            self.assertEqual(td.main(['diff', '--baseline', bp, '--candidate', cp]), 0)
            self.assertEqual(td.main(['diff', '--baseline', bp, '--candidate', dp]), 1)
            self.assertEqual(td.main(['diff', '--baseline', bp, '--candidate', '/nonexistent']), 2)

    def test_is_empty_does_not_mutate(self):
        base = _snapshot(traces={'a': {'x': '1'}}, metrics=['m1'])
        cand = _snapshot(traces={'a': {'x': '2'}}, metrics=[])
        result = td.diff_snapshots(base, cand)
        td._is_empty(result)
        out = td.format_diff(result)
        self.assertIn('CHANGED', out)
        self.assertIn('REMOVED metric: m1', out)


class TestCollection(unittest.TestCase):
    def test_parse_lookback(self):
        self.assertEqual(td._parse_lookback('1h'), timedelta(hours=1))
        self.assertEqual(td._parse_lookback('30m'), timedelta(minutes=30))
        self.assertEqual(td._parse_lookback('2d'), timedelta(days=2))
        with self.assertRaises(ValueError):
            td._parse_lookback('bogus')

    def test_collect_traces_v3_otlp(self):
        # Real Jaeger v3 OTLP JSON shape.
        response = {'result': {'resourceSpans': [{
            'resource': {'attributes': [
                {'key': 'service.name', 'value': {'stringValue': 'ad'}},
                {'key': 'process.pid', 'value': {'intValue': '42'}},
            ]},
            'scopeSpans': [{'spans': [
                {'name': 'op1'}, {'name': 'op2'}]}]}]}}
        captured = []

        def fake_get(url):
            captured.append(url)
            return response

        with mock.patch.object(td, '_get_json', side_effect=fake_get):
            spans = td.collect_traces('ad', START, END)
        self.assertEqual(set(spans), {'op1', 'op2'})
        self.assertEqual(spans['op1'].get('service.name'), 'ad')
        self.assertNotIn('process.pid', spans['op1'])
        url = captured[0]
        self.assertIn('/jaeger/ui/api/v3/traces', url)
        self.assertIn('query.num_traces=100', url)
        self.assertIn('query.start_time_min=2026-12-05T08%3A00%3A00Z', url)
        self.assertIn('query.start_time_max=2026-12-05T09%3A00%3A00Z', url)
        self.assertNotIn('processes', url)
        self.assertNotIn('query.limit', url)

    def test_collect_traces_missing_fields(self):
        with mock.patch.object(td, '_get_json', return_value={}):
            self.assertEqual(td.collect_traces('ad', START, END), {})
        with mock.patch.object(td, '_get_json',
        return_value={'result': {'resourceSpans': []}}):
            self.assertEqual(td.collect_traces('ad', START, END), {})

    def test_collect_metrics_series_window(self):
        captured = []

        def fake_get(url):
            captured.append(url)
            return {'status': 'success',
                    'data': [{'__name__': 'm1'}, {'__name__': 'm2'}]}

        with mock.patch.object(td, '_get_json', side_effect=fake_get):
            names = td.collect_metrics('currency', START, END)
        self.assertEqual(names, ['m1', 'm2'])
        url = captured[0]
        self.assertIn('/api/v1/series', url)
        self.assertIn('opentelemetry-demo%2Fcurrency', url)
        self.assertIn('start=', url)
        self.assertIn('end=', url)

    def test_collect_metrics_bad_status(self):
        with mock.patch.object(td, '_get_json',
        return_value={'status': 'error'}):
            with self.assertRaises(td.BackendError):
                td.collect_metrics('ad', START, END)

    def test_collect_logs_term_and_range(self):
        captured = []

        def fake_post(url, body):
            captured.append((url, body))
            return {'hits': {'hits': [{'_source': {
                'attributes': {'http.method': 'GET'},
                'resource': {'service.name': 'ad'}}}]}}

        with mock.patch.object(td, '_post_json', side_effect=fake_post):
            logs = td.collect_logs('ad', START, END)
        self.assertIn('http.method', logs)
        body = captured[0][1]
        self.assertEqual(
            body['query']['bool']['filter'][0],
            {'term': {'resource.service.name.keyword': 'ad'}})
        rng = body['query']['bool']['filter'][1]['range']['@timestamp']
        self.assertEqual(rng['gte'], START.isoformat())
        self.assertEqual(body['sort'], [{'@timestamp': {'order': 'desc'}}])

    def test_collect_logs_empty_ok(self):
        with mock.patch.object(td, '_post_json',
        return_value={'hits': {'hits': []}}):
            self.assertEqual(td.collect_logs('ad', START, END), {})

    def test_build_snapshot_partial_signals_ok(self):
        # Services like flagd emit no logs; image-provider no metrics/logs.
        with mock.patch.object(td, 'collect_traces', return_value={'op': {}}), \
                mock.patch.object(td, 'collect_metrics', return_value=[]), \
                mock.patch.object(td, 'collect_logs', return_value={}):
            snap = td.build_snapshot('flagd', '1h')
        self.assertEqual(snap['telemetry']['metrics'], [])
        self.assertEqual(snap['telemetry']['logs'], {})

    def test_build_snapshot_all_empty_fails(self):
        with mock.patch.object(td, 'collect_traces', return_value={}), \
                mock.patch.object(td, 'collect_metrics', return_value=[]), \
                mock.patch.object(td, 'collect_logs', return_value={}):
            with self.assertRaises(td.BackendError):
                td.build_snapshot('nonexistent', '1h')

    def test_build_snapshot_backend_failure(self):
        with mock.patch.object(td, 'collect_traces',
            side_effect=td.BackendError('jaeger down')):
            with self.assertRaises(td.BackendError):
                td.build_snapshot('ad', '1h')


if __name__ == '__main__':
    unittest.main()
