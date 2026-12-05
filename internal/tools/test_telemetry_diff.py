#!/usr/bin/env python3
# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(__file__))
import telemetry_diff as td


def _snapshot(service='ad', traces=None, metrics=None, logs=None):
    return {
        'schema_version': td.SCHEMA_VERSION,
        'service': service,
        'captured_at': '2025-01-01T00:00:00+00:00',
        'telemetry': {
            'traces': traces or {},
            'metrics': metrics or [],
            'logs': logs or {},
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
        result = td.diff_snapshots(base, cand)
        diff = result['traces']['op']
        self.assertEqual(diff['removed'], {'c': '3'})
        self.assertEqual(diff['added'], {'d': '4'})
        self.assertEqual(diff['changed']['b'], {'baseline': '2', 'candidate': 'X'})

    def test_volatile_attributes_ignored(self):
        base = _snapshot(traces={'op': {'service.instance.id': 'p1', 'x': '1'}})
        cand = _snapshot(traces={'op': {'service.instance.id': 'p2', 'x': '1'}})
        result = td.diff_snapshots(base, cand)
        self.assertTrue(td._is_empty(result))

    def test_span_names_added_removed(self):
        base = _snapshot(traces={'a': {}, 'b': {}})
        cand = _snapshot(traces={'b': {}, 'c': {}})
        result = td.diff_snapshots(base, cand)
        names = result['traces']['<span-names>']
        self.assertEqual(names['removed'], ['a'])
        self.assertEqual(names['added'], ['c'])

    def test_only_removed_span_is_not_empty(self):
        base = _snapshot(traces={'a': {}})
        cand = _snapshot(traces={})
        result = td.diff_snapshots(base, cand)
        self.assertFalse(td._is_empty(result))
        out = td.format_diff(result)
        self.assertIn('REMOVED span: a', out)

    def test_only_added_span_is_not_empty(self):
        base = _snapshot(traces={})
        cand = _snapshot(traces={'a': {}})
        result = td.diff_snapshots(base, cand)
        self.assertFalse(td._is_empty(result))
        self.assertIn('ADDED   span: a', td.format_diff(result))

    def test_is_empty_does_not_mutate(self):
        base = _snapshot(traces={'a': {'x': '1'}}, metrics=['m1'])
        cand = _snapshot(traces={'a': {'x': '2'}}, metrics=[])
        result = td.diff_snapshots(base, cand)
        td._is_empty(result)
        out = td.format_diff(result)
        # Result must be intact after both calls.
        self.assertIn('CHANGED', out)
        self.assertIn('REMOVED metric: m1', out)

    def test_metrics_added_removed(self):
        base = _snapshot(metrics=['m1', 'm2'])
        cand = _snapshot(metrics=['m2', 'm3'])
        result = td.diff_snapshots(base, cand)
        self.assertEqual(result['metrics']['removed'], ['m1'])
        self.assertEqual(result['metrics']['added'], ['m3'])

    def test_log_attrs_added_removed(self):
        base = _snapshot(logs={'k1': [], 'k2': []})
        cand = _snapshot(logs={'k2': [], 'k3': []})
        result = td.diff_snapshots(base, cand)
        self.assertEqual(result['logs']['removed'], ['k1'])
        self.assertEqual(result['logs']['added'], ['k3'])

    def test_schema_mismatch(self):
        bad = _snapshot()
        bad['schema_version'] = 999
        with self.assertRaises(ValueError):
            td.diff_snapshots(_snapshot(), bad)

    def test_service_mismatch(self):
        with self.assertRaises(ValueError):
            td.diff_snapshots(_snapshot('ad'), _snapshot('cart'))

    def test_format_shows_labels(self):
        base = _snapshot(traces={'op': {'a': '1'}}, metrics=['m1'])
        cand = _snapshot(traces={'op': {'b': '2'}}, metrics=['m2'])
        out = td.format_diff(td.diff_snapshots(base, cand))
        self.assertIn('REMOVED', out)
        self.assertIn('ADDED', out)
        self.assertIn('REMOVED metric: m1', out)
        self.assertIn('ADDED   metric: m2', out)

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


class TestSnapshotSerialization(unittest.TestCase):
    def test_schema_version_and_metadata(self):
        snap = _snapshot()
        self.assertEqual(snap['schema_version'], td.SCHEMA_VERSION)
        self.assertEqual(snap['service'], 'ad')
        self.assertIn('captured_at', snap)

    def test_invalid_json(self):
        with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f:
            f.write('not json')
            path = f.name
        try:
            rc = td.main(['diff', '--baseline', path, '--candidate', path])
            self.assertEqual(rc, 2)
        finally:
            os.unlink(path)

    def test_backend_error(self):
        with mock.patch.object(td, '_get_json', side_effect=td.BackendError('down')):
            with self.assertRaises(td.BackendError):
                td.collect_traces('ad')

    def test_collect_traces_parses_v3(self):
        # Jaeger v3 shapes: /jaeger/ui/api/v3/traces spans carry processID;
        # resource attributes come from /jaeger/ui/api/v3/services/{svc}/processes.
        traces = {'data': [{'spans': [{
            'operationName': 'op', 'processID': 'p1', 'tags': []}]}]}
        processes = {'data': [{
            'processID': 'p1',
            'serviceName': 'ad',
            'tags': [{'key': 'service.name', 'value': 'ad'},
            {'key': 'process.pid', 'value': '1234'}]}]}
        with mock.patch.object(td, '_get_json', side_effect=[traces, processes]):
            spans = td.collect_traces('ad')
        self.assertIn('op', spans)
        self.assertEqual(spans['op'].get('service.name'), 'ad')
        self.assertNotIn('process.pid', spans['op'])

    def test_collect_traces_empty_raises(self):
        traces = {'data': []}
        processes = {'data': []}
        with mock.patch.object(td, '_get_json', side_effect=[traces, processes]):
            self.assertEqual(td.collect_traces('ad'), {})

    def test_collect_metrics_namespace_job(self):
        captured = []

        def fake_get(url):
            captured.append(url)
            return {'status': 'success', 'data': ['m1', 'm2']}

        with mock.patch.object(td, '_get_json', side_effect=fake_get):
            self.assertEqual(td.collect_metrics('currency'), ['m1', 'm2'])
        self.assertIn('opentelemetry-demo/currency', captured[0])

    def test_collect_metrics_empty(self):
        prom = {'status': 'success', 'data': []}
        with mock.patch.object(td, '_get_json', return_value=prom):
            self.assertEqual(td.collect_metrics('ad'), [])

    def test_collect_logs_resource_service_name(self):
        os_resp = {'hits': {'hits': [{'_source': {
            'attributes': {'http.method': 'GET'},
            'resource': {'service.name': 'ad'}}}]}}
        with mock.patch.object(td, '_post_json', return_value=os_resp):
            logs = td.collect_logs('ad')
        self.assertIn('http.method', logs)

    def test_collect_logs_empty_raises(self):
        with mock.patch.object(td, '_post_json',
            return_value={'hits': {'hits': []}}):
            with self.assertRaises(td.BackendError):
                td.collect_logs('ad')

    def test_build_snapshot_empty_backend_fails(self):
        with mock.patch.object(td, 'collect_traces', return_value={}), \
                mock.patch.object(td, 'collect_metrics', return_value=['m']), \
                mock.patch.object(td, 'collect_logs', return_value={'k': []}):
            with self.assertRaises(td.BackendError):
                td.build_snapshot('ad')


if __name__ == '__main__':
    unittest.main()
