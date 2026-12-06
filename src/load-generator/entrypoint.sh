#!/bin/sh
# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

# Match the other demo services, which read IPV6_ENABLED and bind to "::"
# when it is true. "::" is dual-stack on Linux, so it accepts IPv6 and
# IPv4-mapped connections; otherwise keep the IPv4-only bind.
if [ "${IPV6_ENABLED:-false}" = "true" ]; then
    export LOCUST_WEB_HOST="${LOCUST_WEB_HOST:-::}"
else
    export LOCUST_WEB_HOST="${LOCUST_WEB_HOST:-0.0.0.0}"
fi

exec locust --skip-log-setup "$@"
