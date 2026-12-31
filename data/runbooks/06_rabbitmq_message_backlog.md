# RabbitMQ Message Backlog

Symptoms: `document.ingestion` queue depth > 500. Check consumer prefetch count, inspect `document.dlq` for poison pills, and scale `ingestion-service` workers.
