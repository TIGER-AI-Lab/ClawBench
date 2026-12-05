# Browser runtimes

By default ClawBench launches Chromium inside its own container. You can point it at a managed remote browser instead — useful when the host cannot run containers comfortably, or when you want the provider to handle scaling and session replay.

`--browser-runtime` accepts `local` (default), `kernel`, `browserbase`, `webrouter`, `remote-cdp`, and `steel`. **`steel` is reserved and not implemented yet** — selecting it raises an error; use `webrouter` with the `steel` backend to run on Steel.

## Local container (default)

Nothing to configure. Chromium, Xvfb, ffmpeg, noVNC, and the recorder/interceptor all run in the task container; the session video lands at `recording.mp4`.

## Kernel

Put the key in `.env.local`:

```dotenv
KERNEL_API_KEY=...
```

Then select the runtime on a single or batch run:

```bash
uv run clawbench-run test-cases/v1/<case> your-model \
  --browser-runtime kernel

uv run clawbench-batch --models your-model --all-cases \
  --browser-runtime kernel
```

Kernel runs use ClawBench's existing CDP action capture, screenshots, HTTP logging, and request interception. ClawBench starts a Kernel replay with each browser and downloads the completed video to `data/recording.mp4` before deleting the session.

Provider options are passed as JSON. Supported fields are `stealth`, `region`, `proxy`, and `tags`:

```bash
uv run clawbench-batch --models your-model --all-cases \
  --browser-runtime kernel \
  --browser-runtime-options '{"stealth":true,"region":"us-east"}'
```

Set `KERNEL_BASE_URL` to override the default `https://api.onkernel.com` API endpoint. Batch concurrency defaults to **1**; raise `--max-concurrent` only as far as your Kernel account limit allows.

## WebRouter

[WebRouter](https://github.com/Nimbleway/webrouter) opens the browser through one `open_browser` call on Steel, Browserbase, Hyperbrowser, Anchor, or Kernel, and ClawBench attaches to the CDP URL it returns. It is an optional dependency, so add it to the run:

```dotenv
# .env.local: only the key for the backend you select is read
STEEL_API_KEY=...
```

```bash
uv run --with 'webrouter>=0.17' clawbench-run test-cases/v1/<case> your-model \
  --browser-runtime webrouter \
  --browser-runtime-options '{"backend":"steel"}'
```

`backend` defaults to `steel` and accepts `steel`, `browserbase`, `hyperbrowser`, `anchor`, `kernel`, and `local`. ClawBench passes WebRouter only `<BACKEND>_API_KEY` for the selected backend and builds the router with `use_environment=False`, so other keys in the environment are never used. The other supported fields are `proxy_country`, `stealth` (`off`, `low`, or `high`), `solve_captchas`, and `provider_options`; a backend that does not support one rejects the run before a session opens.

Runs use ClawBench's CDP action capture, screenshots, HTTP logging, and request interception. ClawBench does not download a provider recording for this runtime, and it releases the session through WebRouter when the run ends. The keyless `local` backend starts Chromium on the host with DevTools on `127.0.0.1`, which the task container cannot reach, so use it only to check the session lifecycle. Batch concurrency defaults to **1**.

See the [WebRouter browser documentation](https://docs.webrouter.net/) for each backend's options.

## Browserbase

Put the key in `.env.local`:

```dotenv
BROWSERBASE_API_KEY=bb_...
```

Then select the runtime on a single or batch run:

```bash
uv run clawbench-run test-cases/v1/<case> your-model \
  --browser-runtime browserbase

uv run clawbench-batch --models your-model --all-cases \
  --browser-runtime browserbase
```

Browserbase runs reuse the same CDP action capture, screenshots, HTTP logging, and request interception as local runs, so scoring is unchanged. The provider records the video: instead of a local `recording.mp4`, the Browserbase Session Inspector URL is stored as `browser_runtime.recording_url` in `run-meta.json`.

Provider options are passed as JSON:

```bash
uv run clawbench-batch --models your-model --all-cases \
  --browser-runtime browserbase \
  --browser-runtime-options '{"region":"us-west-2","proxies":true}'
```

**Concurrency.** `--max-concurrent` defaults to **1** with Browserbase (2 for local runs) because parallel sessions consume provider quota. Raise it only as far as your plan's concurrent-session limit allows.

## Attaching to a browser you already run

```bash
uv run clawbench-run test-cases/v1/<case> your-model \
  --browser-runtime remote-cdp --browser-cdp-url ws://localhost:9222/devtools/browser/<id>
```

Recording and interception attach to that session instead of starting a browser — the same mechanism the Hermes and Pi harnesses use internally.

Related: [`docs/cli.md`](cli.md) · [`docs/harbor.md`](harbor.md)
