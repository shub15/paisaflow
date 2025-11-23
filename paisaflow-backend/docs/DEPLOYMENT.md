# 🚀 PaisaFlow Backend - Deployment Guide

## Overview

Complete deployment guide for PaisaFlow backend covering Docker, Google Cloud Platform, monitoring, and production best practices.

## 📋 Prerequisites

- Docker & Docker Compose installed
- Google Cloud Platform account (for GCP deployment)
- PostgreSQL 14+
- Redis 6+
- MongoDB 5+
- Python 3.10+

---

## 🐳 Docker Deployment

### 1. Environment Configuration

Create `.env` file from template:

```bash
cp .env.example .env
```

Update the following variables:

```env
# Application
APP_NAME=PaisaFlow
SECRET_KEY=your-secret-key-here  # Generate with: openssl rand -hex 32
DEBUG=False

# Database
DATABASE_URL=postgresql+asyncpg://user:password@postgres:5432/paisaflow
REDIS_URL=redis://redis:6379/0
MONGODB_URL=mongodb://mongo:27017/paisaflow

# Google Cloud
GOOGLE_APPLICATION_CREDENTIALS=/app/credentials/gcp-key.json

# ML Settings
LSTM_HIDDEN_SIZE=128
LSTM_NUM_LAYERS=2
SEQUENCE_LENGTH=12

# Agent Settings
AGENT_CHECK_INTERVAL_HOURS=6
SURPLUS_THRESHOLD_PERCENTAGE=20
```

### 2. Build and Run

```bash
# Build images
docker-compose build

# Start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Check service status
docker-compose ps
```

### 3. Initialize Database

```bash
# Run migrations
docker-compose exec api alembic upgrade head

# Create initial admin user (optional)
docker-compose exec api python scripts/create_admin.py
```

### 4. Verify Deployment

```bash
# Health check
curl http://localhost:8000/health

# API documentation
open http://localhost:8000/docs

# Flower (Celery monitoring)
open http://localhost:5555
```

---

## ☁️ Google Cloud Platform Deployment

### Architecture

```
Internet → Cloud Load Balancer → Cloud Run (API)
                                   ↓
                          Cloud SQL (PostgreSQL)
                          Memorystore (Redis)
                          MongoDB Atlas
                          Cloud Storage (Models)
```

### 1. Setup GCP Project

```bash
# Set project
gcloud config set project paisaflow-prod

# Enable required APIs
gcloud services enable \
    run.googleapis.com \
    sql-component.googleapis.com \
    redis.googleapis.com \
    storage-api.googleapis.com \
    cloudscheduler.googleapis.com
```

### 2. Create Cloud SQL Instance

```bash
# Create PostgreSQL instance
gcloud sql instances create paisaflow-db \
    --database-version=POSTGRES_14 \
    --tier=db-f1-micro \
    --region=asia-south1 \
    --root-password=YOUR_PASSWORD

# Create database
gcloud sql databases create paisaflow \
    --instance=paisaflow-db

# Create user
gcloud sql users create paisaflow_user \
    --instance=paisaflow-db \
    --password=USER_PASSWORD
```

### 3. Create Redis Instance

```bash
# Create Memorystore Redis
gcloud redis instances create paisaflow-redis \
    --size=1 \
    --region=asia-south1 \
    --redis-version=redis_6_x
```

### 4. Setup Cloud Storage

```bash
# Create bucket for ML models
gsutil mb -l asia-south1 gs://paisaflow-models

# Set lifecycle policy
gsutil lifecycle set model-lifecycle.json gs://paisaflow-models
```

### 5. Build and Deploy to Cloud Run

```bash
# Build container
gcloud builds submit --tag gcr.io/paisaflow-prod/api

# Deploy to Cloud Run
gcloud run deploy paisaflow-api \
    --image gcr.io/paisaflow-prod/api \
    --platform managed \
    --region asia-south1 \
    --allow-unauthenticated \
    --set-env-vars DATABASE_URL=$DATABASE_URL \
    --set-env-vars REDIS_URL=$REDIS_URL \
    --set-env-vars SECRET_KEY=$SECRET_KEY \
    --min-instances 1 \
    --max-instances 10 \
    --memory 2Gi \
    --cpu 2
```

### 6. Setup Cloud Scheduler for Celery Beat

```bash
# Create scheduler jobs
gcloud scheduler jobs create http run-agents \
    --schedule="0 */6 * * *" \
    --uri="https://paisaflow-api-xxx.run.app/api/v1/tasks/trigger-agents" \
    --http-method=POST \
    --oidc-service-account-email=scheduler@paisaflow-prod.iam.gserviceaccount.com

gcloud scheduler jobs create http update-tiers \
    --schedule="0 0 * * *" \
    --uri="https://paisaflow-api-xxx.run.app/api/v1/tasks/update-tiers" \
    --http-method=POST
```

---

## 📊 Monitoring & Logging

### 1. Cloud Logging

```bash
# View logs
gcloud logging read "resource.type=cloud_run_revision" --limit 50

# Create log-based metrics
gcloud logging metrics create api_errors \
    --description="API error count" \
    --log-filter='severity>=ERROR'
```

### 2. Cloud Monitoring

Create dashboards for:
- **API Performance**: Request rate, latency, error rate
- **Database**: Connection pool, query time, deadlocks
- **Celery**: Task success rate, queue length, execution time
- **ML Models**: Prediction accuracy, inference time

### 3. Alerting Policies

```bash
# High error rate alert
gcloud alpha monitoring policies create \
    --notification-channels=CHANNEL_ID \
    --display-name="High API Error Rate" \
    --condition-threshold-value=10 \
    --condition-threshold-duration=300s
```

### 4. Application Performance Monitoring

Use Google Cloud Trace for:
- Request tracing
- Database query analysis
- External API call monitoring

---

## 🔒 Security Best Practices

### 1. Secrets Management

```bash
# Store secrets in Secret Manager
echo -n "your-secret-key" | gcloud secrets create app-secret-key --data-file=-

# Grant access to Cloud Run
gcloud secrets add-iam-policy-binding app-secret-key \
    --member=serviceAccount:SERVICE_ACCOUNT \
    --role=roles/secretmanager.secretAccessor
```

### 2. Network Security

- Enable VPC Service Controls
- Use Cloud Armor for DDoS protection
- Implement rate limiting
- Enable HTTPS only

### 3. Database Security

- Enable SSL connections
- Use private IP for Cloud SQL
- Regular automated backups
- Point-in-time recovery enabled

---

## 🔄 CI/CD Pipeline

### GitHub Actions Workflow

```yaml
name: Deploy to GCP

on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    
    steps:
    - uses: actions/checkout@v2
    
    - name: Setup Cloud SDK
      uses: google-github-actions/setup-gcloud@v0
      with:
        service_account_key: ${{ secrets.GCP_SA_KEY }}
        project_id: paisaflow-prod
    
    - name: Build and Push
      run: |
        gcloud builds submit --tag gcr.io/paisaflow-prod/api
    
    - name: Deploy to Cloud Run
      run: |
        gcloud run deploy paisaflow-api \
          --image gcr.io/paisaflow-prod/api \
          --platform managed \
          --region asia-south1
    
    - name: Run Migrations
      run: |
        gcloud run jobs execute migrate-db
```

---

## 📈 Scaling Configuration

### Auto-scaling Settings

```yaml
# Cloud Run auto-scaling
min_instances: 1
max_instances: 100
target_cpu_utilization: 70
target_concurrency: 80
```

### Database Connection Pooling

```python
# app/database.py
engine = create_async_engine(
    DATABASE_URL,
    pool_size=20,
    max_overflow=10,
    pool_pre_ping=True,
    pool_recycle=3600
)
```

---

## 🧪 Production Checklist

### Pre-Deployment

- [ ] All tests passing (`pytest --cov=app`)
- [ ] Database migrations tested
- [ ] Environment variables configured
- [ ] Secrets stored securely
- [ ] SSL certificates configured
- [ ] Monitoring dashboards created
- [ ] Alerting policies set up
- [ ] Backup strategy implemented
- [ ] Disaster recovery plan documented

### Post-Deployment

- [ ] Health checks passing
- [ ] API documentation accessible
- [ ] Celery workers running
- [ ] Background tasks executing
- [ ] Logs flowing to Cloud Logging
- [ ] Metrics appearing in dashboards
- [ ] Test transactions processed
- [ ] Load testing completed
- [ ] Security scan passed

---

## 🔧 Maintenance

### Database Backups

```bash
# Manual backup
gcloud sql backups create \
    --instance=paisaflow-db \
    --description="Pre-deployment backup"

# Automated backups (already enabled)
gcloud sql instances patch paisaflow-db \
    --backup-start-time=02:00
```

### Model Updates

```bash
# Upload new model
gsutil cp models/lstm_v2.pt gs://paisaflow-models/

# Update model version in database
# (handled automatically by retraining task)
```

### Database Migrations

```bash
# Create migration
alembic revision --autogenerate -m "description"

# Apply migration
alembic upgrade head

# Rollback if needed
alembic downgrade -1
```

---

## 📞 Support & Troubleshooting

### Common Issues

**Issue**: Database connection timeout
**Solution**: Check Cloud SQL proxy, verify connection string

**Issue**: Celery tasks not executing
**Solution**: Verify Redis connection, check worker logs

**Issue**: High API latency
**Solution**: Check database query performance, enable caching

### Logs Location

- **API Logs**: Cloud Logging → Cloud Run
- **Celery Logs**: Cloud Logging → Compute Engine
- **Database Logs**: Cloud SQL → Logs

### Health Endpoints

- API Health: `GET /health`
- Database: `GET /health/db`
- Redis: `GET /health/redis`
- Celery: `GET /health/celery`

---

## 🎯 Performance Optimization

### Caching Strategy

```python
# Redis caching for predictions
@cache(ttl=3600)
async def get_user_prediction(user_id: int):
    # Expensive prediction calculation
    pass
```

### Database Indexing

```sql
-- Add indexes for common queries
CREATE INDEX idx_transactions_user_date 
ON transactions(user_id, transaction_date DESC);

CREATE INDEX idx_predictions_user_month 
ON predictions(user_id, prediction_month, prediction_year);
```

### CDN for Static Assets

Use Cloud CDN for:
- API documentation
- Static files
- Model artifacts (if public)

---

**Deployment Status**: Production-Ready ✅
