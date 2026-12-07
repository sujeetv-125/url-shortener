# URL Shortener

A small URL-shortening service built with FastAPI, Redis, Docker Compose, and a static frontend.

## Features

- Shortens HTTP and HTTPS URLs.
- Adds `https://` when a user enters a bare hostname.
- Uses cryptographically secure, collision-checked 8-character codes.
- Stores links in Redis with a 24-hour TTL.
- Validates URL schemes and limits URL length.
- Restricts browser CORS origins through configuration.
- Includes API tests and container vulnerability scanning in CI.

## Run locally

### Prerequisites

- Docker Engine
- Docker Compose plugin

Start the services:

```bash
docker compose up --build
```

Open the frontend at [http://localhost:3000](http://localhost:3000). The API is available at [http://localhost:8000](http://localhost:8000), with interactive API documentation at `/docs`.

## Configuration

| Variable | Default | Description |
| --- | --- | --- |
| `REDIS_HOST` | `localhost` | Redis hostname |
| `REDIS_PORT` | `6379` | Redis port |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated browser origins allowed to call the API |

Set `CORS_ORIGINS` to the exact frontend origins used by your deployment. Do not use a wildcard for a public deployment.

## API

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/api/health` | Checks Redis connectivity |
| POST | `/api/shorten` | Creates a short link |
| GET | `/r/{short_id}` | Looks up the original URL |

Example request:

```json
{
  "url": "https://example.com/a-long-path"
}
```

Short links expire after 24 hours. The lookup endpoint returns the destination as JSON; the frontend handles navigation.

## Tests

Install development dependencies and run:

```bash
python -m pip install -r api/requirements-dev.txt
cd api
pytest -q
```

## Security and production notes

- Only HTTP and HTTPS destination URLs are accepted.
- Short codes use a cryptographically secure random source and Redis `NX` writes to avoid overwriting an existing code.
- Redis is not published to the host in the provided Compose setup.
- CORS is restricted to configured origins.
- A URL shortener is inherently an open-redirect service. Before exposing it publicly, add per-IP rate limiting, abuse reporting, destination reputation checks, monitoring, and an acceptable-use policy.
- Run the container scan and review dependency updates before deployment. Keep Redis and the API behind a trusted network boundary.
