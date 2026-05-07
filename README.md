# Language Agent System

A full-stack language improvement platform with multi-personality coaches and real-time evaluation.

## Project Structure

```
language-agent/
├── backend/                 # FastAPI backend
│   ├── src/
│   │   ├── app/            # FastAPI application
│   │   ├── langchain_app/  # LangChain logic
│   │   └── tests/          # Unit tests
│   ├── requirements.txt    # Python dependencies
│   ├── requirements-dev.txt # Development dependencies
│   └── pyproject.toml      # Python project config
├── frontend/                # React frontend
│   ├── src/                # Source code
│   ├── public/             # Static assets
│   └── scripts/            # Build scripts
├── .env.example            # Environment variables template
├── docker-compose.yml      # Local infrastructure
└── .gitignore             # Git ignore rules
```

## Setup Instructions

### Prerequisites

- Python 3.9+
- Node.js 18+
- Docker and Docker Compose

### Backend Setup

1. Navigate to the backend directory:

   ```bash
   cd backend
   ```

2. Create a virtual environment:

   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   pip install -r requirements-dev.txt
   ```

4. Copy environment variables:
   ```bash
   cp ../.env.example ../.env
   ```
   Edit `.env` with your actual API keys.

### Frontend Setup

1. Navigate to the frontend directory:

   ```bash
   cd frontend
   ```

2. Install dependencies:
   ```bash
   npm install
   ```

### Infrastructure Setup

1. Start local MongoDB:

   ```bash
   docker-compose up -d mongodb
   ```

2. Start Phoenix for LLM tracing/observability:
   ```bash
   docker-compose up -d phoenix
   ```
   Phoenix UI is available at `http://localhost:6006`.

### Docker Setup (Full Stack)

1. Copy environment variables:
   ```bash
   cp .env.example .env
   ```
   Edit `.env` with your actual API keys.

2. Start all services:
   ```bash
   docker-compose up --build
   ```

3. The backend will be available at `http://localhost:8000`
   - Health check: `http://localhost:8000/health`
   - API docs: `http://localhost:8000/docs`

### Running the Application

- Backend: `uvicorn src.app.main:app --reload`
- Frontend: `npm start`

## Development

- Run tests: `pytest`
- Format code: `black .`
- Lint: `flake8`

## License

MIT
