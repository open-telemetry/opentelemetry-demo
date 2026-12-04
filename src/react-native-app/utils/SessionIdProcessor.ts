// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0
import { Span, SpanProcessor } from "@opentelemetry/sdk-trace";
import { sessionManager } from "@/utils/TelemetrySession";

export class SessionIdProcessor implements SpanProcessor {
  forceFlush(): Promise<void> {
    return Promise.resolve();
  }

  onStart(span: Span): void {
    const sessionId = sessionManager.getSessionId();
    if (sessionId) {
      span.setAttribute("session.id", sessionId);
    }
  }

  onEnd(): void {}

  shutdown(): Promise<void> {
    return Promise.resolve();
  }
}
