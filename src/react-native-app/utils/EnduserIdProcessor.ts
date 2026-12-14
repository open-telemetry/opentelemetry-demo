// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0
import { Span, SpanProcessor } from "@opentelemetry/sdk-trace";

export class EnduserIdProcessor implements SpanProcessor {
  constructor(private readonly userId: string) {}

  forceFlush(): Promise<void> {
    return Promise.resolve();
  }

  onStart(span: Span): void {
    span.setAttribute("enduser.id", this.userId);
  }

  onEnd(): void {}

  shutdown(): Promise<void> {
    return Promise.resolve();
  }
}
