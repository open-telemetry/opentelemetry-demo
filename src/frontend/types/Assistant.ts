/**
 * Copyright The OpenTelemetry Authors
 * SPDX-License-Identifier: Apache-2.0
 */

export interface IAssistantMessage {
  role: 'user' | 'assistant';
  content: string;
}

export interface IAssistantReply {
  reply: string;
}

export const ASSISTANT_REPLAY_MISS_ERROR =
  'No recorded answer matches that question. Try a recorded prompt or configure a live model.';
