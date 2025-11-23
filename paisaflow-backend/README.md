# 🚀 PaisaFlow Backend - AI Financial Coach API

**PaisaFlow** is an AI-powered financial coaching platform for gig workers and irregular income earners in India. Built with FastAPI, LSTM neural networks, and agentic architecture.

## 📋 Features

- 🤖 **LSTM-based Income Forecasting** - Predict P10/P50/P90 income ranges
- 📊 **Smart Budget Tiers** - Survival, Comfortable, and Surplus budgets
- 💰 **Four-Layer Reserve System** - Structured emergency fund strategy
- 📸 **OCR Bank Statements** - Extract transactions from PDFs/images
- 💬 **SMS Parsing** - Automatic transaction detection from SMS
- 🎯 **Proactive Agents** - Shortfall warnings, surplus alerts, pattern insights
- 📱 **Real-time Notifications** - Stay informed about your finances
- 🔐 **JWT Authentication** - Secure user authentication
- 📈 **Continuous Learning** - Model retraining with new data

## 🏗️ Architecture

FastAPI Backend
├── REST API Layer (FastAPI)
├── ML Service (PyTorch LSTM)
├── Agentic System (Proactive Coaching)
├── Background Tasks (Celery + Redis)
├── Database (PostgreSQL)
└── Cloud Services (Google Cloud Vision, Gemini)

text

## 🛠️ Tech Stack

- **Framework**: FastAPI 0.109+
- **Deep Learning**: PyTorch 2.1+
- **Database**: PostgreSQL 15+ with SQLAlchemy
- **Task Queue**: Celery + Redis
- **OCR**: Google Cloud Vision API
- **Authentication**: JWT (OAuth2)
- **Containerization**: Docker + Docker Compose

## 📦 Installation

### Prerequisites

- Python 3.11+
- PostgreSQL 15+
- Redis 7+
- Docker & Docker Compose (for containerized deployment)
- Google Cloud account (for OCR services)

### Local Development Setup

1. **Clone the repository**
git clone https://github.com/yourusername/paisaflow-backend.git
cd paisaflow-backend

text

2. **Create virtual environment**
python -m venv venv
source venv/bin/activate # On Windows: venv\Scripts\activate

text

3. **Install dependencies**
pip install -r requirements.txt

text

4. **Set up environment variables**
cp .env.example .env

Edit .env with your configuration
text

5. **Initialize database**
Create database
createdb paisaflow_db

Run migrations
alembic upgrade head

Or use init script
python scripts/init_db.py

text

6. **Train initial model** (optional for testing)
python scripts/train_initial_model.py

text

7. **Run the application**
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

text

8. **Start Celery workers** (in separate terminals)
Worker
celery -A app.tasks.celery_app worker --loglevel=info

Beat scheduler
celery -A app.tasks.celery_app beat --loglevel=info

text

## 🐳 Docker Deployment

### Using Docker Compose

1. **Set environment variables**
cp .env.example .env

Configure your .env file
text

2. **Build and start services**
docker-compose up -d --build

text

3. **Run database migrations**
docker-compose exec api alembic revision --autogenerate -m "Initial migration" (optional)
docker-compose exec api alembic upgrade head

text

4. **View logs**
docker-compose logs -f api

text

5. **Stop services**
docker-compose down

text

### Production Deployment

For production deployment, consider:

1. **Use a managed PostgreSQL** (AWS RDS, Google Cloud SQL)
2. **Use Redis clusters** for high availability
3. **Deploy with Kubernetes** for scalability
4. **Set up HTTPS** with SSL certificates
5. **Configure monitoring** (Prometheus, Grafana)
6. **Set up CI/CD** (GitHub Actions, GitLab CI)

## 📚 API Documentation

Once the application is running, access:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **OpenAPI JSON**: http://localhost:8000/api/openapi.json

## 🔑 API Endpoints Overview

### Authentication
- `POST /api/v1/auth/register` - Register new user
- `POST /api/v1/auth/login` - Login and get JWT token
- `GET /api/v1/auth/me` - Get current user info

### Transactions
- `POST /api/v1/transactions` - Add transaction
- `GET /api/v1/transactions` - List transactions
- `GET /api/v1/transactions/summary` - Get summary statistics

### OCR & SMS
- `POST /api/v1/ocr/upload-statement` - Upload bank statement
- `POST /api/v1/sms/parse` - Parse SMS transaction
- `POST /api/v1/sms/parse-bulk` - Parse multiple SMS

### Predictions
- `POST /api/v1/predictions` - Generate income prediction
- `GET /api/v1/predictions/latest` - Get latest prediction
- `GET /api/v1/predictions/current-tier` - Get current budget tier

### Recommendations
- `GET /api/v1/recommendations/notifications` - Get notifications
- `POST /api/v1/recommendations/notifications/{id}/read` - Mark as read

## 🧪 Testing

Run tests
pytest

With coverage
pytest --cov=app tests/

Specific test file
pytest tests/test_auth.py

text

## 🗄️ Database Migrations

Create new migration
alembic revision --autogenerate -m "description"

Apply migrations
alembic upgrade head

Rollback
alembic downgrade -1

text

## 🔧 Configuration

Key environment variables:

Application
SECRET_KEY=your-secret-key
DEBUG=False

Database
DATABASE_URL=postgresql://user:pass@localhost:5432/db
DATABASE_URL_ASYNC=postgresql+asyncpg://user:pass@localhost:5432/db

Redis
REDIS_URL=redis://localhost:6379/0

Google Cloud
GOOGLE_APPLICATION_CREDENTIALS=./service-account.json
GCP_PROJECT_ID=your-project-id

ML Model
LSTM_HIDDEN_SIZE=64
LSTM_NUM_LAYERS=2
SEQUENCE_LENGTH=12

Agents
AGENT_CHECK_INTERVAL_HOURS=6
SHORTFALL_PREDICTION_DAYS=14

text

## 📊 Monitoring

The application includes:

- Health check endpoint: `/health`
- Structured logging with Loguru
- Celery task monitoring
- Database connection pooling

## 🤝 Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit changes (`git commit -m 'Add AmazingFeature'`)
4. Push to branch (`git push origin feature/AmazingFeature`)
5. Open Pull Request

## 📝 License

This project is licensed under the MIT License.

## 👥 Authors

- Shubham Maity - Initial work

## 🙏 Acknowledgments

- FastAPI framework
- PyTorch team
- Google Cloud Vision API
- Open source community

## 📞 Support

For support, email support@paisaflow.in or open an issue in the repository.

---

**Built with ❤️ for India's gig economy workers**