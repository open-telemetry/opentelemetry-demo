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
const persistIntervalMs = 5 * 1000;

const createSession = (now: number): TelemetrySession => ({
  id: v4(),
  startedAt: now,
  lastActivityAt: now,
});

const isActive = (session: TelemetrySession, now: number) =>
  now - session.startedAt < maxDurationMs &&
  now - session.lastActivityAt < inactivityTimeoutMs;

const parseSession = (value: string | null): TelemetrySession | undefined => {
  if (!value) {
    return undefined;
  }

  try {
    const session = JSON.parse(value);
    if (
      typeof session?.id === "string" &&
      typeof session.startedAt === "number" &&
      typeof session.lastActivityAt === "number"
    ) {
      return session;
    }
  } catch {
    return undefined;
  }

  return undefined;
};

const SessionManager = () => {
  let current: TelemetrySession | undefined;
  let lastPersistedAt = 0;

  const persist = (session: TelemetrySession, now: number) => {
    lastPersistedAt = now;
    AsyncStorage.setItem(storageKey, JSON.stringify(session)).catch(() =>
      console.warn("failed to persist the telemetry session"),
    );
  };

  return {
    async start() {
      const stored = await AsyncStorage.getItem(storageKey).catch(() => null);
      current = parseSession(stored) ?? createSession(Date.now());
    },

    getSessionId(): string | undefined {
      if (!current) {
        return undefined;
      }

      const now = Date.now();
      const rotated = !isActive(current, now);
      current = rotated
        ? createSession(now)
        : { ...current, lastActivityAt: now };

      if (rotated || now - lastPersistedAt >= persistIntervalMs) {
        persist(current, now);
      }

      return current.id;
    },
  };
};

export const sessionManager = SessionManager();
