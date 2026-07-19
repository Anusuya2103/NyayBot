# NyayBot Backend

AI-powered legal assistant for India - backend service.

## Features

- Multilingual support (English, Tamil)
- Voice input via Sarvam AI ASR
- Legal document retrieval and explanation
- Complaint drafting
- Government authority locator
- Secure authentication with JWT
- Multi-agent AI system

## Tech Stack

- Python 3.12
- FastAPI
- PostgreSQL (Async)
- Redis
- Docker & Docker Compose
- NVIDIA NIM (LLM)
- Sarvam AI (ASR)

## Quick Start

### Prerequisites

- Python 3.12+
- PostgreSQL 15+
- Redis 7+
- Docker & Docker Compose (optional)

### Installation

```bash
# Clone repository
git clone <repository-url>
cd nyaybot/backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Setup environment variables
cp .env.example .env
# Edit .env with your configurations

# Run database migrations
alembic upgrade head

# Start the server
uvicorn app.main:app --reload