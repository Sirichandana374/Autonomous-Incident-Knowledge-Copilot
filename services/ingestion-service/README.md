# Document Ingestion Microservice

Asynchronous document ingestion pipeline (Port `8001`) supporting PDF, DOCX, TXT, Markdown, JSON, and CSV.
- Consumes `document.uploaded` events from RabbitMQ (`document.ingestion` queue) with 3 retries and `document.dlq` dead-lettering.
- Extracts text preserving page numbers, performs semantic boundary chunking, generates 384-d embeddings, and stores `pgvector` + `TSVECTOR` rows in PostgreSQL.
