# PaisaFlow Backend

PaisaFlow is an AI-powered personal finance management application that helps users track expenses, predict future spending, and receive proactive financial advice.

## Features

- Expense tracking and categorization
- OCR receipt processing
- SMS transaction parsing
- AI-powered spending predictions
- Proactive financial agents
- Personalized recommendations

## Tech Stack

- **Backend**: FastAPI (Python)
- **Database**: PostgreSQL with SQLAlchemy ORM
- **ML**: TensorFlow, scikit-learn
- **Task Queue**: Celery with Redis
- **Authentication**: JWT
- **Deployment**: Docker, Docker Compose

## Setup

1. Clone the repository
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Set up environment variables (copy .env.example to .env and modify as needed)
4. Initialize the database:
   ```bash
   python scripts/init_db.py
   ```
5. Run the application:
   ```bash
   uvicorn app.main:app --reload
   ```

# Setup
1. ```bash
    git clone <repo>
    ```
2. ```bash
    cd paisaflow-backend
    ```
3. ```bash
   cp .env.example .env
   ```
# Edit .env with your credentials

# Option 1: Docker (Recommended)
1. ```bash
    docker-compose up -d --build
    ```
2. ```bash
    docker-compose exec api alembic upgrade head
    ```
3. ```bash
    docker-compose exec api python scripts/train_initial_model.py
    ```

# Option 2: Local development
1. ```bash
    python -m venv venv
    ```
2. ```bash
    source venv/bin/activate
    ```
3. ```bash
    uvicorn app.main:app --reload
    ```
4. ```bash
    pip install -r requirements.txt
    ```
4. ```bash
    python scripts/init_db.py
    ```
5. ```bash
    python scripts/train_initial_model.py
    ```
6. ```bash
    uvicorn app.main:app --reload
    ```

# Access API documentation
```bash
http://localhost:8000/docs
```

## Project Structure

```
paisaflow-backend/
├── app/
│   ├── main.py              # FastAPI application entry point
│   ├── config.py            # Configuration management
│   ├── database.py          # Database connection & session
│   ├── models/              # SQLAlchemy ORM models
│   ├── schemas/             # Pydantic models for validation
│   ├── routers/             # API route handlers
│   ├── services/            # Business logic layer
│   ├── ml/                  # Machine learning components
│   ├── agents/              # Proactive agent system
│   ├── utils/               # Utility functions
│   └── tasks/               # Background tasks
├── alembic/                 # Database migrations
├── tests/                   # Test suite
├── scripts/                 # Utility scripts
├── .env.example             # Environment variables template
├── alembic.ini              # Alembic configuration
├── docker-compose.yml       # Docker orchestration
├── Dockerfile               # Application container
├── requirements.txt         # Python dependencies
└── README.md                # Setup instructions
```

## API Documentation

Once the server is running, visit:

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## License

MIT
