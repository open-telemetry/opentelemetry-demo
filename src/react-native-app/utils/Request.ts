// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0
/**
 * Copied with modification from src/frontend/utils/Request.ts
 */
import { Context, context, propagation } from "@opentelemetry/api";
import getFrontendProxyURL from "@/utils/Settings";
import SessionGateway from "@/gateways/Session.gateway";
import { sessionManager } from "@/utils/TelemetrySession";

const sessionContext = async (parentContext: Context) => {
  const { userId } = await SessionGateway.getSession();
  const sessionId = sessionManager.getSessionId();
  let baggage = (propagation.getBaggage(parentContext) || propagation.createBaggage())
    .setEntry("enduser.id", { value: userId });
  if (sessionId) {
    baggage = baggage.setEntry("session.id", { value: sessionId });
  }
  return propagation.setBaggage(parentContext, baggage);
};

interface IRequestParams {
  url: string;
  body?: object;
  method?: "GET" | "POST" | "PUT" | "DELETE";
  queryParams?: Record<string, any>;
  headers?: Record<string, string>;
}

const request = async <T>({
  url = "",
  method = "GET",
  body,
  queryParams = {},
  headers = {
    "content-type": "application/json",
  },
}: IRequestParams): Promise<T> => {
  const parentContext = context.active();
  const [proxyURL, requestContext] = await Promise.all([
    getFrontendProxyURL(),
    sessionContext(parentContext),
  ]);
  const requestURL = `${proxyURL}${url}?${new URLSearchParams(queryParams).toString()}`;
  const requestBody = body ? JSON.stringify(body) : undefined;
  const response = await context.with(requestContext, () =>
    fetch(requestURL, {
      method,
      body: requestBody,
      headers,
    }),
  );

  const responseText = await response.text();
  let data;
  try {
    data = responseText ? JSON.parse(responseText) : undefined;
  } catch (err) {
    if (response.ok) {
      throw err;
    }
    data = undefined;
  }

  if (!response.ok) {
    throw new Error(data?.error || `Request failed with status ${response.status}`);
  }

  return data as T;
};

export default request;
