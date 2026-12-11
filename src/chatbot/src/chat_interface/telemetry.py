# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0


def exclude_startup_events_telemetry(scope):
    # Gradio starts its long-lived queue-processing tasks inside the
    # /startup-events request handler. If FastAPI's native telemetry span is
    # active there, those tasks inherit its context and every later query is
    # parented to the same trace. Excluding telemetry for this one request
    # keeps per-query traces isolated. See issue #4106 and the upstream
    # report at https://github.com/gradio-app/gradio/issues/14124.
    # This workaround can be removed once a fixed Gradio release starts the
    # queue tasks outside the request scope and the chatbot image is bumped
    # to a version containing that fix.
    path = scope.get("path", "").rstrip("/")
    return scope.get("type") == "http" and path.endswith(
        "/gradio_api/startup-events"
    )
