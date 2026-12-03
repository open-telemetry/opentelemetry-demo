// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0
import "react-native-get-random-values";
import { v4 } from "uuid";
import AsyncStorage from "@react-native-async-storage/async-storage";

interface TelemetrySession {
  id: string;
  startedAt: number;
  lastActivityAt: number;
}

const storageKey = "telemetry_session";
const maxDurationMs = 4 * 60 * 60 * 1000;
const inactivityTimeoutMs = 30 * 60 * 1000;

const createSession = (now: number): TelemetrySession => ({
  id: v4(),
  startedAt: now,
  lastActivityAt: now,
});

const isActive = (session: TelemetrySession, now: number) =>
  now - session.startedAt < maxDurationMs &&
  now - session.lastActivityAt < inactivityTimeoutMs;

const SessionManager = () => {
  let current: TelemetrySession | undefined;

  return {
    async start() {
      const stored = await AsyncStorage.getItem(storageKey);
      current = stored
        ? (JSON.parse(stored) as TelemetrySession)
        : createSession(Date.now());
    },

    getSessionId(): string | undefined {
      if (!current) {
        return undefined;
      }

      const now = Date.now();
      current = isActive(current, now)
        ? { ...current, lastActivityAt: now }
        : createSession(now);

      AsyncStorage.setItem(storageKey, JSON.stringify(current)).catch(() =>
        console.warn("failed to persist the telemetry session"),
      );

      return current.id;
    },
  };
};

export const sessionManager = SessionManager();
