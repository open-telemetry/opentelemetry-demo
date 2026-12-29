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

export const ASSISTANT_SAMPLE_QUESTIONS = [
  'Show all available products in the store.',
  'What currencies are supported by the Astronomy Shop?',
  'What current promotions are available on binoculars?',
] as const;

export const ASSISTANT_REPLAY_MISS_ERROR =
  'No recorded answer matches that question. Try a recorded prompt or configure a live model.';
