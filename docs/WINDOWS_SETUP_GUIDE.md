# Windows Local Setup Guide

## Prerequisites
1. **Docker Desktop for Windows** (with WSL 2 backend enabled)
2. **Python 3.11+** (ensure `Add Python to PATH` is checked during installation)
3. **Node.js 20 LTS**
4. **Git for Windows**

## Quick Start (Docker Compose)
1. Open PowerShell in the repository root:
   ```powershell
   Copy-Item .env.example .env
   ```
2. (Optional) Edit `.env` to add your `GEMINI_API_KEY` (leave `MOCK_LLM_MODE=true` to test without API costs).
3. Start the entire stack:
   ```powershell
   docker compose up --build
   ```
4. Run database migrations & seed demo data:
   ```powershell
   docker compose exec api-gateway alembic upgrade head
   python scripts/generate_demo_data.py
   python scripts/seed_data.py
   ```
5. Open:
   - **Frontend Dashboard**: `http://localhost:3000`
   - **API Gateway Swagger Docs**: `http://localhost:8000/docs`
   - **RabbitMQ Management**: `http://localhost:15672`
