# LocalStack SQS Observability Test Environment

A local test environment for AWS authentication, SQS operations, and performance analysis using the centralized [nick-workspace](https://github.com/Nakhtsihal/nick-workspace) Python packages.

## Architecture

```text
Python application (aioboto3)
  |-- STS AssumeRole / SQS operations --> LocalStack
  |-- nick-logger   -- OTLP HTTP ------> Loki
  |-- nick-tracers  -- OTLP HTTP ------> Tempo
  |-- nick-metrics  -- HTTP exporter <-- Prometheus
  `-- nick-profiler -- Pyroscope API --> Pyroscope
                                          |
                                       Grafana
```

LocalStack and Grafana LGTM run in Docker Compose. The Python application runs on the host. Grafana LGTM bundles Loki, Prometheus, Tempo, Pyroscope, and an OpenTelemetry collector.

## Prerequisites

- Docker with Docker Compose
- Python 3.13 or newer, subject to the project's Python requirement (tested with Python 3.15.2)
- uv
- Access to the nick-workspace Git repository

The environment was verified on macOS with Docker Desktop. Prometheus uses `host.docker.internal` to reach the host exporter; other Docker environments may require additional host networking configuration.

## Project structure

```text
localstack/
├── init/
│   └── init-aws.sh
├── src/localstack/
│   ├── __init__.py
│   ├── auth.py
│   ├── config.py
│   ├── main.py
│   └── sqs.py
├── docker-compose.yaml
├── prometheus.yaml
├── pyproject.toml
├── uv.lock
└── .env
```

| File | Responsibility |
|---|---|
| `config.py` | Loads and validates AWS configuration. |
| `auth.py` | Creates AWS sessions and obtains temporary credentials through STS AssumeRole. |
| `sqs.py` | Creates queues, sends messages, and receives messages. |
| `main.py` | Configures observability, runs the workload, measures execution time, and shuts down components. |
| `init/init-aws.sh` | Creates the IAM role and assigns its permissions during LocalStack initialization. |
| `docker-compose.yaml` | Defines LocalStack and Grafana LGTM services. |
| `prometheus.yaml` | Configures Prometheus to scrape the application exporter every five seconds. |

## Setup and execution

Run the following commands from the project root.

### 1. Install dependencies

```bash
uv sync
```

### 2. Configure the environment

Create a `.env` file with the following local test values:

```dotenv
AWS_ACCESS_KEY_ID=test
AWS_SECRET_ACCESS_KEY=test
AWS_DEFAULT_REGION=eu-central-1
AWS_ENDPOINT_URL=http://localhost:4566
AWS_ROLE_ARN=arn:aws:iam::000000000000:role/sqs-role
AWS_EXTERNAL_ID=localstack-external-id
```

These are LocalStack test credentials, not production AWS credentials.

### 3. Start the infrastructure

```bash
chmod +x init/init-aws.sh
docker compose up -d
docker compose ps
```

Wait until both services are healthy. LocalStack uses version `4.12.0`; Grafana LGTM is pinned by image digest in the Compose configuration.

Verify the initialization hook:

```bash
curl -s http://localhost:4566/_localstack/init/ready
```

The response should contain `"completed": true` and a `SUCCESSFUL` state for `init-aws.sh`.

### 4. Run the application

```bash
uv run --env-file .env python -m localstack.main
```

The application executes 100 sequential workflows. Each workflow obtains temporary AWS credentials, creates or retrieves the `test-queue` queue, sends a message, and receives messages. It prints total workload duration and average workflow duration, then waits 30 seconds to allow Prometheus to scrape the final metrics before shutting down.

## AWS authentication

The initialization script creates `sqs-role` with a trust policy allowing `sts:AssumeRole` for the local account root principal and an `sts:ExternalId` condition. The role has an inline policy permitting `sqs:CreateQueue`, `sqs:SendMessage`, and `sqs:ReceiveMessage` for `test-queue` in `eu-central-1`.

The application uses the temporary access key, secret key, and session token returned by STS to create its SQS session.

## Observability

| Component | Package | Endpoint |
|---|---|---|
| Grafana UI | Grafana LGTM | `http://localhost:3000` |
| Logs | `nick-logger` | `http://localhost:4318/v1/logs` |
| Traces | `nick-tracers[aws]` | `http://localhost:4318/v1/traces` |
| Metrics | `nick-metrics` | `http://localhost:8000/metrics` |
| Profiling | `nick-profiler` | `http://localhost:4040` |
| AWS API | LocalStack | `http://localhost:4566` |

Open Grafana at `http://localhost:3000`. Select a time range covering the application run.

### Logs — Loki

In Explore, select Loki and execute:

```logql
{service_name="localstack-sqs"}
```

A successful 100-workflow run produces 300 SQS INFO logs.

### Metrics — Prometheus

In Explore, select Prometheus. Completed operations:

```promql
aws_operations_total
```

Expected final counter value: 100 for each of `assume_role`, `create_queue`, `send_message`, and `receive_messages`.

Average operation duration in milliseconds:

```promql
(aws_operation_duration_seconds_sum / aws_operation_duration_seconds_count) * 1000
```

Estimated P95 operation duration in milliseconds:

```promql
histogram_quantile(0.95, sum by (le, operation) (aws_operation_duration_seconds_bucket)) * 1000
```

These queries summarize cumulative observations for the current process. The histogram percentile is an estimate based on bucket boundaries.

To check the exporter while the application is running:

```bash
curl -s http://localhost:8000/metrics
```

To check the Prometheus scrape target:

```promql
up{job="localstack-sqs"}
```

The target is expected to become unavailable after the application shuts down. Use a historical time range covering the run to inspect collected samples.

### Traces — Tempo

In Explore, select Tempo and execute:

```traceql
{ resource.service.name = "localstack-sqs" }
```

Each successful workflow is expected to contain a parent `localstack-sqs-workflow` span and four automatically instrumented AWS spans: `STS.AssumeRole`, `SQS.CreateQueue`, `SQS.SendMessage`, and `SQS.ReceiveMessage`.

### Profiling — Pyroscope

Open Drilldown → Profiles, select service `localstack-sqs`, choose `cpu (process_cpu)`, and open the flame graph. Inspect self and total CPU time to identify expensive functions and call paths.

## Performance observations

The following results were obtained locally with all observability components enabled and 100 sequential workflows.

| Run | Total workload time | Average workflow time |
|---|---:|---:|
| Before infrastructure recreation | 11.640 s | 116.40 ms |
| After automatic IAM initialization | 11.650 s | 116.50 ms |

The workload timer excludes observability initialization, the final 30-second wait, and shutdown. Operation histograms measure method wall-clock duration, including client creation and applicable logging, rather than only AWS request latency.

An earlier profiling run identified repeated SDK client creation and JSON model loading as potential CPU hotspots. Approximate operation durations read from Grafana during that run were:

| Operation | Mean | Estimated P95 |
|---|---:|---:|
| AssumeRole | 51 ms | 90 ms |
| CreateQueue | 48 ms | 73 ms |
| SendMessage | 8 ms | 12 ms |
| ReceiveMessages | 8.5 ms | 18 ms |

Potential improvements include reusing AWS sessions and clients and avoiding repeated role assumption or queue creation where application semantics permit. These changes were not implemented or benchmarked. The earlier CPU profile covered a time range containing more than one run, so its attribution is indicative rather than an isolated benchmark.

## Limitations

- LocalStack accepted the configured ExternalId, but strict enforcement of the trust-policy condition was not confirmed in the tested configuration.
- The initialization script assumes a fresh LocalStack state; creating an already existing role can fail.
- Received messages are not deleted. Queue contents can accumulate across runs, and received message IDs need not match the most recently sent message.
- The measurements are local observations, not production AWS benchmarks or a controlled estimate of observability overhead.
- Deployment was verified on the existing macOS environment; a separate clean-machine installation was not tested.

## Stop the environment

```bash
docker compose stop
```

Grafana data is stored in the named `grafana-lgtm-data` volume. LocalStack state is not configured for persistent storage across container recreation. Do not remove the Grafana volume if historical observability data must be retained.
