#!/bin/sh
# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

if [ "${IPV6_ENABLED:-false}" = "true" ]; then
    export LOCUST_WEB_HOST="${LOCUST_WEB_HOST:-::}"
else
    export LOCUST_WEB_HOST="${LOCUST_WEB_HOST:-0.0.0.0}"
fi

exec locust --skip-log-setup "$@"
