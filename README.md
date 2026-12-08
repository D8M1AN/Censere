
## Website demo

The website (in `web/`, built on Lovable) values a company with the trained model
`models/hist_gradient_model.joblib`, served by the API in `api/`.

Needs [uv](https://docs.astral.sh/uv/) and Node.js (`brew install node`). Then:

```bash
make demo
```

This starts the API on port 8000 and opens the website at http://localhost:5173.
If the API is not running, the website still works with a demo model and says so in the top bar.

### On Google Cloud Run

The Docker image builds the website and the API serves it, so one Cloud Run service gives
the website at `/` and the API at `/predict`, `/api/...` and `/docs`.

```bash
make deploy_website SERVICE=<service name> GCP_REGION=<region> GCP_PROJECT=<project id>
```

Google builds the image from the `Dockerfile` (no Docker needed locally) and prints the URL.
