// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

const {NodeSDK} = require('@opentelemetry/sdk-node');
const {getNodeAutoInstrumentations} = require('@opentelemetry/auto-instrumentations-node');
const {OTLPTraceExporter} = require('@opentelemetry/exporter-trace-otlp-proto');
const {OTLPMetricExporter} = require('@opentelemetry/exporter-metrics-otlp-proto');
const {OTLPLogExporter} = require('@opentelemetry/exporter-logs-otlp-proto');
const {BaggageSpanProcessor} = require('@opentelemetry/baggage-span-processor');
const {BatchSpanProcessor} = require('@opentelemetry/sdk-trace');
const {BatchLogRecordProcessor} = require('@opentelemetry/sdk-logs');
const {PeriodicExportingMetricReader} = require('@opentelemetry/sdk-metrics');
const {alibabaCloudEcsDetector} = require('@opentelemetry/resource-detector-alibaba-cloud');
const {awsEc2Detector, awsEksDetector} = require('@opentelemetry/resource-detector-aws');
const {containerDetector} = require('@opentelemetry/resource-detector-container');
const {gcpDetector} = require('@opentelemetry/resource-detector-gcp');
const {envDetector, hostDetector, osDetector, processDetector} = require('@opentelemetry/resources');

const BAGGAGE_SPAN_ATTRIBUTES = ['session.id', 'enduser.id'];

// The Next.js standalone server binds to HOSTNAME. When IPv6 is enabled on the
// Compose network, bind the dual-stack wildcard so the frontend accepts both
// IPv4 and IPv6 connections.
// https://github.com/open-telemetry/opentelemetry-demo/issues/4467
if (process.env.IPV6_ENABLED === 'true') {
  process.env.HOSTNAME = '::';
}

const sdk = new NodeSDK({
  instrumentations: getNodeAutoInstrumentations(),
  spanProcessors: [
    new BaggageSpanProcessor(key => BAGGAGE_SPAN_ATTRIBUTES.includes(key)),
    new BatchSpanProcessor({ exporter: new OTLPTraceExporter() })
  ],
  logRecordProcessors: [
    new BatchLogRecordProcessor({ exporter: new OTLPLogExporter() })
  ],
  metricReaders: [
    new PeriodicExportingMetricReader({ exporter: new OTLPMetricExporter() }),
  ],
  resourceDetectors: [
    containerDetector,
    envDetector,
    hostDetector,
    osDetector,
    processDetector,
    alibabaCloudEcsDetector,
    awsEksDetector,
    awsEc2Detector,
    gcpDetector,
  ],
});

sdk.start();
