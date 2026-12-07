
## Website demo

The website (in `web/`, built on Lovable) values a company with the trained model
`models/hist_gradient_model.joblib`, served by the API in `api/`.

Needs [uv](https://docs.astral.sh/uv/) and Node.js (`brew install node`). Then:

```bash
make demo
```

This starts the API on port 8000 and opens the website at http://localhost:5173.
If the API is not running, the website still works with a demo model and says so in the top bar.
