# LiteLLM fallback and alias repro

This is a local test with a fake failing provider. The citation checker sends its existing Responses API request to LiteLLM on port 4000 via `OPENAI_BASE_URL`. It authenticates with the local proxy key. The backup group uses real OpenAI `gpt-4o-mini` and the upstream key stays in the proxy's environment. Both providers in the alias repro are local stubs.

Tested on Windows with Python 3.12.1 and LiteLLM **1.114.2**. The [PowerShell runbook](RUNBOOK.md) has the environment setup, three proxy runs and evidence commands. The first run uses these entry points from the repo root in separate terminals.

```powershell
& .\litellm-demo\.venv\Scripts\python.exe .\litellm-demo\stub.py
& .\litellm-demo\.venv\Scripts\litellm.exe --host 127.0.0.1 --port 4000 --config litellm-demo/config-fallback.yaml --debug
& .\litellm-demo\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

## Checker fallback

The [LIGO example](../demo-examples.md) returned HTTP 200, `supported`, and the quote “This is the first direct detection of gravitational waves and the first observation of a binary black hole merger.” The quote passed the checker's guard. These are excerpts from the stub, the proxy and the proxy response headers, in that order.

```text
"POST /fail/responses HTTP/1.1" 503 -
Falling back to model_group = openai-backup
Successful fallback b/w models.
x-litellm-model-group: openai-backup
x-litellm-attempted-retries: 0
x-litellm-attempted-fallbacks: 1
```

Raw logs and response captures are written to the ignored `evidence/` folder. [LiteLLM fallback docs](https://docs.litellm.ai/docs/proxy/reliability) · [Responses API docs](https://docs.litellm.ai/docs/response_api)

## Alias repro

[#54968](https://github.com/BerriAI/litellm/issues/54968) reproduced on 1.114.2. Both requests returned HTTP 200 with model `second` and text `ok`. The workaround removes `head` from the fallback list for `my-router` while keeping `my-router: head` as the alias.

| [Issue config](repro-54968/config.yaml) | [Workaround config](repro-54968/config-workaround.yaml) |
| --- | --- |
| `fail request 1` | `fail request 1` |
| `fail request 2` | `ok request 1` |
| `ok request 1` | |

### Why the first provider is called twice

The installed Python `make_core` delegates to the compiled Rust router. In the matching v1.114.2 source, `resolve_request` resolves `my-router` to `head` for deployment selection, while the candidate's request name stays `my-router`. [`router_core.py`, lines 51–55](https://github.com/BerriAI/litellm/blob/v1.114.2/litellm/router_core.py#L51-L55) · [`resolve.rs`, lines 386–390](https://github.com/BerriAI/litellm/blob/v1.114.2/litellm/rust/crates/router-core/src/resolve.rs#L386-L390) · [`select.rs`, lines 813–821](https://github.com/BerriAI/litellm/blob/v1.114.2/litellm/rust/crates/router-core/src/select.rs#L813-L821)

After the 503, `routed_name` yields no override because the request name is still `my-router`, so `run_fallbacks` records `my-router` as attempted and admits the distinct entry `head`. [`call.rs`, lines 1609–1614](https://github.com/BerriAI/litellm/blob/v1.114.2/litellm/rust/crates/router-core/src/call.rs#L1609-L1614) · [`routed_name`, lines 2052–2055](https://github.com/BerriAI/litellm/blob/v1.114.2/litellm/rust/crates/router-core/src/call.rs#L2052-L2055) · [`run_fallbacks`, lines 640–647](https://github.com/BerriAI/litellm/blob/v1.114.2/litellm/rust/crates/router-core/src/call.rs#L640-L647) and [718–725](https://github.com/BerriAI/litellm/blob/v1.114.2/litellm/rust/crates/router-core/src/call.rs#L718-L725)

`python -m pytest` returned **23 passed** in the demo environment.
