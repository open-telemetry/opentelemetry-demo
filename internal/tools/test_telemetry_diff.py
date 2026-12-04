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

    def test_per_service_separation(self):
        # Resource attributes are kept per span name; two services with the
        # same span name and different attributes must not be conflated.
        base_ad = _snapshot('ad', traces={'op': {'v': 'ad'}})
        cand_ad = _snapshot('ad', traces={'op': {'v': 'ad', 'w': 'new'}})
        result = td.diff_snapshots(base_ad, cand_ad)
        self.assertEqual(result['traces']['op']['added'], {'w': 'new'})
        # Snapshots for different services are rejected, not merged.
        base_cart = _snapshot('cart', traces={'op': {'v': 'cart'}})
        with self.assertRaises(ValueError):
            td.diff_snapshots(base_ad, base_cart)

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
        with mock.patch.object(td, '_get_json',
                               side_effect=td.BackendError('down')):
            with self.assertRaises(td.BackendError):
                td.collect_traces('ad')

    def test_collect_traces_parses(self):
        # Real Jaeger shapes: /api/traces spans carry processID; resource
        # attributes come from /api/processes.
        traces = {'data': [{'spans': [{
            'operationName': 'op', 'processID': 'p1', 'tags': []}]}]}
        processes = {'data': {'ad': [{
            'processID': 'p1',
            'tags': [{'key': 'service.name', 'value': 'ad'},
                     {'key': 'process.pid', 'value': '1234'}]}]}}
        with mock.patch.object(td, '_get_json',
                               side_effect=[traces, processes]):
            spans = td.collect_traces('ad')
        self.assertIn('op', spans)
        self.assertEqual(spans['op'].get('service.name'), 'ad')
        # Volatile process attributes are filtered at collection time.
        self.assertNotIn('process.pid', spans['op'])

    def test_collect_metrics(self):
        prom = {'status': 'success', 'data': ['m1', 'm2']}
        with mock.patch.object(td, '_get_json', return_value=prom):
            self.assertEqual(td.collect_metrics('ad'), ['m1', 'm2'])

    def test_collect_logs(self):
        os_resp = {'hits': {'hits': [{'_source': {
            'attributes': {'http.method': 'GET'},
            'resource': {'attributes': {'service.name': 'ad'}}}}]}}
        with mock.patch.object(td, '_post_json', return_value=os_resp):
            logs = td.collect_logs('ad')
        self.assertIn('http.method', logs)


if __name__ == '__main__':
    unittest.main()
