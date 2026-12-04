# Citation Support Checker

Check whether a paper's abstract supports a sentence that cites it.

## Run locally

Use Python 3.12 and set `OPENAI_API_KEY` in the environment before starting the server. OpenAlex lookups use the public API.

```sh
python -m pip install -r requirements.txt
python -m uvicorn app:app
```

Open http://127.0.0.1:8000 or send a JSON object with `sentence` and `doi` to `POST /check`.

## Tests

```sh
python -m pip install -r requirements-dev.txt
python -m pytest
```

## Limits

The checker uses abstracts only and accepts one sentence and one DOI at a time. The verdict is a model judgment. The only hard check is whether the quote occurs in the abstract after normalizing case and whitespace. This is a demo with no benchmark or accuracy claim.
