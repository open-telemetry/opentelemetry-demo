# Load Generator

The load generator creates simulated traffic to the demo.

## Accessing the Load Generator

You can access the web interface to Locust at `http://localhost:8080/loadgen/`.

## Modifying the Load Generator

Please see the [Locust
documentation](https://docs.locust.io/en/stable/writing-a-locustfile.html) to
learn more about modifying the locustfile.

## Configuration

The web UI binds to `0.0.0.0` by default. When `IPV6_ENABLED=true` in the
root `.env` file, Locust binds to `::` instead, which accepts both IPv6 and
IPv4-mapped connections on Linux. `LOCUST_WEB_HOST` in `.env` is the
hostname the frontend-proxy (Envoy) uses to reach Locust; it is unrelated to
Locust's bind address inside the container.

* `LOCUST_BROWSER_TRAFFIC_ENABLED`: when `true`, spawns `WebsiteBrowserUser`
  virtual users that drive a real headless Chromium session against the
  frontend. Each one keeps its browser process alive for its whole lifetime,
  so raising the ratio of these users increases memory usage.
* `LOCUST_HTTP_USER_WEIGHT` / `LOCUST_BROWSER_USER_WEIGHT`: relative [Locust
  weights](https://docs.locust.io/en/stable/writing-a-locustfile.html#weight-of-tasks)
  for `WebsiteUser` (plain HTTP) vs `WebsiteBrowserUser` (real browser),
  defaulting to `9` and `1`. Raise `LOCUST_BROWSER_USER_WEIGHT` for more
  browser/frontend traffic, at the cost of more concurrent Chromium
  processes.
* `loadGeneratorAgenticLoad` (flagd): percentage (0-100) of `ask_agent` task
  invocations that send a request to the agent service. `0` disables agentic
  traffic, `1`-`99` enables it probabilistically, `100` sends a request on every
  invocation. Defaults to `on` (100), preserving the load generator's existing
  agent traffic; lower the percentage to reduce agent requests or set it to `0`
  to disable them. Prompts are loaded from `prompts.json`;
  only prompts with matching VCR cassettes replay cleanly without a real LLM.
