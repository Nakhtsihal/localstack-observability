import asyncio

from time import perf_counter
from localstack.auth import AWSAuth
from localstack.sqs import SQSClient
from localstack.config import AWSConfig
from nick_logger import Logger, JsonFormatter
from nick_logger.otel import OpenTelemetryBackend
from nick_tracers import OpenTelemetryTracingBackend
from nick_metrics import (Metrics, MetricDefinition, PrometheusBackend, PrometheusExporter)
from nick_profiler import PyroscopeBackend

async def main():
    tracing = OpenTelemetryTracingBackend(
        service_name="localstack-sqs",
        endpoint="http://localhost:4318/v1/traces",
        instrument_aws=True
    )
    open_telemetry = OpenTelemetryBackend(
        service_name="localstack-sqs",
        endpoint="http://localhost:4318/v1/logs")
    logger = Logger(formatter=JsonFormatter(), otel_backend=open_telemetry)
    backend = PrometheusBackend()
    metrics = Metrics(backend, logger)
    profiler = PyroscopeBackend(service_name="localstack-sqs", endpoint="http://localhost:4040")
    exporter = PrometheusExporter(backend.registry, port=8000)
    counter_definition = MetricDefinition(
        metric_name="aws_operations_total",
        metric_description="Total completed AWS operations",
        label_names=("operation",)
    )
    histogram_definition = MetricDefinition(
        metric_name="aws_operation_duration_seconds",
        metric_description="AWS operation duration in seconds",
        label_names=("operation",)
    )
    operations_counter = metrics.create_counter(counter_definition)
    operations_duration = metrics.create_histogram(histogram_definition)

    async def measure_operation(operation, awaitable):
        start = perf_counter()
        result = await awaitable
        duration = perf_counter() - start
        operations_counter.increment(
            labels={"operation": operation}
        )
        operations_duration.observe(
            duration,
            labels={"operation": operation}
        )
        return result

    async def run_workflow():
        config = AWSConfig()
        auth = AWSAuth(config)

        with tracing.start_span("localstack-sqs-workflow"):
            await measure_operation(
                "assume_role",
                auth.assume_role()
            )

            sqs = SQSClient(auth, logger)

            queue_url = await measure_operation(
                "create_queue",
                sqs.create_queue("test-queue")
            )

            await measure_operation(
                "send_message",
                sqs.send_message(queue_url, "Hello World")
            )

            messages = await measure_operation(
                "receive_messages",
                sqs.receive_messages(queue_url)
            )

            for message in messages:
                print(message)

    try:
        profiler.start()
        exporter.start()

        start = perf_counter()

        for _ in range(100):
            await run_workflow()

        duration = perf_counter() - start
        average_duration = duration / 100 * 1000
        print(f"Total duration: {duration:.3f} seconds")
        print(f"Average workflow duration: {average_duration:.2f} ms")
        await asyncio.sleep(30)

    finally:
        exporter.stop()
        logger.shutdown()
        tracing.shutdown()
        profiler.shutdown()

if __name__ == "__main__":
    asyncio.run(main())

