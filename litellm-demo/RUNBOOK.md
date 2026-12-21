# Run the LiteLLM demo on Windows

Run every command from the repository root in each PowerShell tab. Use Python 3.10 or newer. The commands below use Python 3.12.

## 1. Install and test

```powershell
git switch litellm-demo
py -3.12 -m venv litellm-demo/.venv
$python = '.\litellm-demo\.venv\Scripts\python.exe'
& $python -m pip install -r litellm-demo/requirements.txt -r requirements-dev.txt
& $python -c "from importlib.metadata import version; print(version('litellm'))"
& $python -m pytest
New-Item -ItemType Directory -Force litellm-demo/evidence | Out-Null
```

Expect the version check to print `1.114.2` and pytest to report 23 passing tests. The evidence folder is Git-ignored.

## 2. Run the citation checker through LiteLLM

**Tab A · failing provider.** This listens on port 8765 and waits for the proxy.

```powershell
& .\litellm-demo\.venv\Scripts\python.exe .\litellm-demo\stub.py |
    Tee-Object -FilePath litellm-demo/evidence/fallback-stub.log
```

**Tab B · proxy.** Set an arbitrary temporary master key starting with `sk-` for this local run. Enter the same value again in tabs C and D wherever prompted. The other prompt takes your real OpenAI key. Both values are held in the process environment. UTF-8 prevents the startup banner from failing when output is piped to a file on Windows.

```powershell
$env:OPENAI_API_KEY = [pscredential]::new('key', (Read-Host 'Real OpenAI key' -AsSecureString)).GetNetworkCredential().Password
$env:LITELLM_MASTER_KEY = [pscredential]::new('key', (Read-Host 'Local proxy master key' -AsSecureString)).GetNetworkCredential().Password
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
& .\litellm-demo\.venv\Scripts\litellm.exe --host 127.0.0.1 --port 4000 --config litellm-demo/config-fallback.yaml --debug 2>&1 |
    Tee-Object -FilePath litellm-demo/evidence/fallback-proxy.log
```

Expect the proxy to start on `127.0.0.1:4000` with the groups `gpt-4o-mini` and `openai-backup`.

**Tab C · checker.** Enter the local proxy key at the prompt. The SDK sends it to LiteLLM at `/v1`. Debug logging captures the proxy's response headers for the actual checker call.

```powershell
$env:OPENAI_API_KEY = [pscredential]::new('key', (Read-Host 'Local proxy master key' -AsSecureString)).GetNetworkCredential().Password
$env:OPENAI_BASE_URL = 'http://127.0.0.1:4000/v1'
$env:OPENAI_LOG = 'debug'
$env:PYTHONIOENCODING = 'utf-8'
& .\litellm-demo\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000 *> litellm-demo/evidence/checker.log
```

**Tab D · check and inspect.** The first two commands should each print 200. Then submit the first case from [demo-examples.md](../demo-examples.md).

```powershell
(Invoke-WebRequest 'http://127.0.0.1:4000/health/liveliness').StatusCode
(Invoke-WebRequest 'http://127.0.0.1:8000/').StatusCode
$check = @{
    sentence = 'LIGO detected gravitational waves from the merger of two black holes.'
    doi = '10.1103/PhysRevLett.116.061102'
} | ConvertTo-Json
Invoke-RestMethod 'http://127.0.0.1:8000/check' -Method Post -ContentType 'application/json' -Body $check |
    ConvertTo-Json -Depth 5 |
    Tee-Object -FilePath litellm-demo/evidence/fallback-response.json
```

Expect `supported` and a quote from the abstract. If you get `cant_tell`, read `reason` first. An OpenAlex error indicates the checker could not obtain evidence. A model API error means you should inspect the stub and proxy logs. The browser at <http://127.0.0.1:8000/> can submit the same example for the recording.

```powershell
Get-Content litellm-demo/evidence/fallback-stub.log
Select-String -Path litellm-demo/evidence/fallback-proxy.log -Pattern 'Falling back to model_group|Successful fallback|POST /v1/responses'
(Select-String -Path litellm-demo/evidence/checker.log -Pattern 'HTTP Response: POST http://127\.0\.0\.1:4000/v1/responses').Line |
    Set-Content litellm-demo/evidence/fallback-headers.txt
Get-Content litellm-demo/evidence/fallback-headers.txt
```

Look for `POST /fail/responses` with status 503 in the stub log. You may also see the proxy's startup model probe. The proxy log should name `openai-backup` and show the successful fallback. The headers come from LiteLLM's `/v1/responses` reply inside `/check` and should include `x-litellm-model-group: openai-backup`, `x-litellm-attempted-retries: 0` and `x-litellm-attempted-fallbacks: 1`. The raw logs stay local.

Stop tabs C, B and A with **Ctrl+C**. In tab B, clear the real key before starting the repro. In tab C, clear the checker environment or close the tab.

```powershell
# Tab B
Remove-Item Env:OPENAI_API_KEY -ErrorAction SilentlyContinue

# Tab C
Remove-Item Env:OPENAI_API_KEY, Env:OPENAI_BASE_URL, Env:OPENAI_LOG -ErrorAction SilentlyContinue
```

## 3. Run #54968 and the workaround

Both upstreams are local stubs. Start with the issue's routing config.

**Tab A**

```powershell
& .\litellm-demo\.venv\Scripts\python.exe .\litellm-demo\repro-54968\stub.py |
    Tee-Object -FilePath litellm-demo/evidence/repro-stub.log
```

Expect the repro stub to listen on port 8765.

**Tab B**

```powershell
& .\litellm-demo\.venv\Scripts\litellm.exe --host 127.0.0.1 --port 4000 --config litellm-demo/repro-54968/config.yaml --debug 2>&1 |
    Tee-Object -FilePath litellm-demo/evidence/repro-proxy.log
```

Expect the proxy to listen on port 4000. This config uses the same local master key from tab B.

**Tab D**

```powershell
$proxyKey = [pscredential]::new('key', (Read-Host 'Local proxy master key' -AsSecureString)).GetNetworkCredential().Password
$headers = @{ Authorization = "Bearer $proxyKey" }
$chat = @{ model = 'my-router'; messages = @(@{role = 'user'; content = 'hi'}) } | ConvertTo-Json -Depth 5
(Invoke-WebRequest 'http://127.0.0.1:4000/health/liveliness').StatusCode
Invoke-RestMethod 'http://127.0.0.1:4000/v1/chat/completions' -Method Post -Headers $headers -ContentType 'application/json' -Body $chat |
    ConvertTo-Json -Depth 8 |
    Tee-Object -FilePath litellm-demo/evidence/repro-response.json
Get-Content litellm-demo/evidence/repro-stub.log
```

The endpoint should return the text `ok` from the second stub. On the verified run, tab A printed `fail request 1`, `fail request 2`, then `ok request 1`.

Stop tabs B and A with **Ctrl+C**. Restart both so the router state and stub counters start fresh.

**Tab A**

```powershell
& .\litellm-demo\.venv\Scripts\python.exe .\litellm-demo\repro-54968\stub.py |
    Tee-Object -FilePath litellm-demo/evidence/workaround-stub.log
```

**Tab B**

```powershell
& .\litellm-demo\.venv\Scripts\litellm.exe --host 127.0.0.1 --port 4000 --config litellm-demo/repro-54968/config-workaround.yaml --debug 2>&1 |
    Tee-Object -FilePath litellm-demo/evidence/workaround-proxy.log
```

Expect the same listeners. The YAML changes one line by removing `head` from the alias's fallback list.

**Tab D**

```powershell
(Invoke-WebRequest 'http://127.0.0.1:4000/health/liveliness').StatusCode
Invoke-RestMethod 'http://127.0.0.1:4000/v1/chat/completions' -Method Post -Headers $headers -ContentType 'application/json' -Body $chat |
    ConvertTo-Json -Depth 8 |
    Tee-Object -FilePath litellm-demo/evidence/workaround-response.json
Get-Content litellm-demo/evidence/workaround-stub.log
```

Expect `ok` and exactly one call to each stub. Compare the logs for both runs before recording the result.

Stop tabs B and A. Close the demo tabs to discard the local master key.

## 4. Trace the duplicate in the installed router

Check which implementation the package uses.

```powershell
Select-String -Path litellm-demo/.venv/Lib/site-packages/litellm/router_core.py -Pattern 'def make_core|return RustCore.build'
```

The installed Python wrapper delegates to the compiled Rust core. In the [matching source](README.md#why-the-first-provider-is-called-twice), trace `my-router` through selection and then look at the name added to the attempted list. The change to the YAML avoids presenting `head` as another hop after its first failure.
