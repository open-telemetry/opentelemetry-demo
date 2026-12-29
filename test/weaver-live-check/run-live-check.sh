#!/usr/bin/env bash
# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0
#
# Runs a demo telemetry test target while a Weaver `registry live-check`
# receives a copy of the live OTLP telemetry, then prints the Weaver report.
#
# Usage: run-live-check.sh <make-target>   (e.g. run-telemetry-tests)
#
# Weaver findings are informational (--fail-on=none in weaver.toml). A
# non-zero Weaver exit means startup, configuration, or ingest failed, which
# fails this script so the problem is visible in CI.

set -uo pipefail

TARGET="${1:?usage: run-live-check.sh <make-target>}"
: "${WEAVER_IMAGE:?WEAVER_IMAGE must be set}"
: "${GITHUB_WORKSPACE:?GITHUB_WORKSPACE must be set}"

# Select the Weaver collector layer instead of the (empty) extras stub. This
# only changes which file the otel-collector container mounts; it does not
# touch the demo images under test.
echo 'OTEL_COLLECTOR_CONFIG_EXTRAS=./src/otel-collector/otelcol-config-weaver.yml' >> .env.override

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

# Weaver can only join the compose network once `make` has created it, so a
# helper waits for the network and then runs live-check in the foreground.
# It exits on its own after the inactivity timeout once the demo is stopped.
# The "done" sentinel lets it bail out early if the test target fails before
# the stack ever came up.
(
  for _ in $(seq 1 60); do
    [ -f "$WORK/done" ] && exit 0
    docker network inspect opentelemetry-demo >/dev/null 2>&1 && break
    sleep 5
  done
  [ -f "$WORK/done" ] && exit 0
  # The collector exports to http://weaver:4318, so the container needs the
  # `weaver` network alias, not just its own name.
  docker run --name weaver-live-check --network opentelemetry-demo \
    --network-alias weaver \
    -v "$GITHUB_WORKSPACE/telemetry-schema:/registry:ro" \
    -v "$GITHUB_WORKSPACE/test/weaver-live-check/weaver.toml:/weaver.toml:ro" \
    "$WEAVER_IMAGE" \
    --config /weaver.toml \
    registry live-check \
      --v2 \
      -r /registry \
      --input-source=otlp \
      --fail-on=none \
      --search-all-attributes \
      --format ansi \
    > "$WORK/weaver.log" 2>&1
  echo "$?" > "$WORK/weaver.rc"
) &
WPID=$!

set +e
make "$TARGET"
TEST_RC=$?
touch "$WORK/done"
wait "$WPID"

if [ -f "$WORK/weaver.log" ]; then
  cat "$WORK/weaver.log"
fi
docker rm -f weaver-live-check >/dev/null 2>&1 || true

if [ ! -f "$WORK/weaver.rc" ]; then
  echo "::warning::Weaver live check never ran (demo stack did not come up)"
  exit "$TEST_RC"
fi

WRC="$(cat "$WORK/weaver.rc")"
if [ "$WRC" != "0" ]; then
  echo "::error::Weaver live check exited with code $WRC (see log above)"
  exit 1
fi

# Weaver exits 0 even when it received nothing, so a broken OTLP path (for
# example the collector never reaching the receiver) would look like a pass.
# The demo always emits telemetry, so zero samples means infrastructure failed.
SAMPLES="$(sed 's/\x1b\[[0-9;]*m//g' "$WORK/weaver.log" | grep -A2 '^Samples' | grep -oE 'total: [0-9]+' | head -1)"
if [ "$SAMPLES" = "total: 0" ]; then
  echo "::error::Weaver live check received no telemetry samples"
  exit 1
fi

exit "$TEST_RC"
