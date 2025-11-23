# 📚 PaisaFlow Backend - Complete API Documentation

## Base URL

- **Development**: `http://localhost:8000`
- **Production**: `https://api.paisaflow.com`

## Authentication

All endpoints (except `/health` and `/auth/*`) require JWT authentication.

### Get Access Token

```http
POST /api/v1/auth/login
Content-Type: application/x-www-form-urlencoded

username=user@example.com&password=yourpassword
```

**Response**:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

### Using the Token

```http
GET /api/v1/reserves/status
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

---

## 💰 Reserve Management

### Get Reserve Status

```http
GET /api/v1/reserves/status
```

**Response**:
```json
{
  "total_balance": 15000.0,
  "total_target": 102000.0,
  "completion_percentage": 14.7,
  "layers": [
    {
      "layer": "immediate_access",
      "name": "Immediate Access",
      "description": "1 week of survival expenses",
      "balance": 5000.0,
      "target": 3750.0,
      "completion_percentage": 133.3,
      "is_complete": true
    }
  ],
  "last_allocation_date": "2025-11-20T10:30:00Z",
  "last_withdrawal_date": null
}
```

### Allocate to Reserve

```http
POST /api/v1/reserves/allocate
Content-Type: application/json

{
  "layer": "immediate_access",
  "amount": 5000.0,
  "note": "Monthly savings"
}
```

**Response**:
```json
{
  "message": "Successfully allocated ₹5000.0 to immediate_access",
  "reserve_status": { /* updated status */ }
}
```

### Withdraw from Reserve

```http
POST /api/v1/reserves/withdraw
Content-Type: application/json

{
  "layer": "immediate_access",
  "amount": 2000.0,
  "reason": "Medical emergency",
  "note": "Hospital bill"
}
```

### Get Allocation Recommendations

```http
GET /api/v1/reserves/recommendations?available_amount=10000
```

**Response**:
```json
{
  "available_amount": 10000.0,
  "recommendations": {
    "immediate_access": 0.0,
    "short_term_buffer": 6000.0,
    "stability_fund": 4000.0,
    "opportunity_fund": 0.0
  },
  "rationale": "💡 Priority: Short-Term Buffer (3 weeks emergency)...",
  "priority_layer": "short_term_buffer"
}
```

### Get Reserve History

```http
GET /api/v1/reserves/history?layer=immediate_access&limit=50
```

### Get Reserve Summary

```http
GET /api/v1/reserves/summary
```

**Response**:
```json
{
  "total_balance": 15000.0,
  "total_target": 102000.0,
  "completion_percentage": 14.7,
  "complete_layers": 1,
  "total_layers": 4,
  "next_priority": "Short-Term Buffer",
  "is_fully_funded": false
}
```

---

## 📊 Budget Tier Management

### Get Current Tier

```http
GET /api/v1/budget-tiers/current
```

**Response**:
```json
{
  "month": 11,
  "year": 2025,
  "current_tier": "comfortable",
  "survival_budget": 15000.0,
  "comfortable_budget": 25000.0,
  "surplus_budget": 35000.0,
  "month_to_date_income": 28000.0,
  "month_to_date_expenses": 18000.0,
  "net_income": 10000.0,
  "recommended_spending_limit": 7000.0,
  "recommended_daily_limit": 700.0,
  "days_remaining_in_month": 10,
  "tier_change_count": 2
}
```

### Check Expense Impact

```http
POST /api/v1/budget-tiers/check-expense
Content-Type: application/json

{
  "amount": 3000.0,
  "category": "entertainment"
}
```

**Response**:
```json
{
  "current_tier": "comfortable",
  "tier_after_expense": "comfortable",
  "tier_will_change": false,
  "is_affordable": true,
  "impact_percentage": 10.7,
  "remaining_budget": 7000.0,
  "message": "💡 This is a significant expense (10.7% of income). Make sure it's necessary."
}
```

### Get Tier Forecast

```http
GET /api/v1/budget-tiers/forecast?months_ahead=3
```

**Response**:
```json
[
  {
    "month": 12,
    "year": 2025,
    "predicted_tier": "comfortable",
    "survival_budget": 15000.0,
    "comfortable_budget": 25000.0,
    "surplus_budget": 35000.0,
    "confidence": 0.85
  }
]
```

### Get Spending Limit

```http
GET /api/v1/budget-tiers/spending-limit
```

### Get Tier Progress

```http
GET /api/v1/budget-tiers/progress
```

**Response**:
```json
{
  "current_tier": "comfortable",
  "next_tier": "surplus",
  "current_income": 28000.0,
  "required_income": 35000.0,
  "income_needed": 7000.0,
  "progress_percentage": 80.0,
  "message": "You need ₹7000.0 more to reach surplus tier"
}
```

### Get Tier History

```http
GET /api/v1/budget-tiers/history?months_back=6
```

### Get Tier Analytics

```http
GET /api/v1/budget-tiers/analytics
```

**Response**:
```json
{
  "current_month": { /* current tier status */ },
  "tier_distribution": {
    "survival": 5,
    "comfortable": 15,
    "surplus": 10
  },
  "average_tier": "comfortable",
  "best_performing_month": {
    "month": 10,
    "year": 2025,
    "tier": "surplus",
    "savings_rate": 35.5
  },
  "overall_savings_rate": 28.3,
  "recommendations": [
    "Maintain current spending habits",
    "Allocate surplus to reserves",
    "Consider skill development investments"
  ],
  "months_analyzed": 6
}
```

---

## 📈 Common Workflows

### 1. Check if Expense is Affordable

```bash
# Step 1: Check expense impact
curl -X POST "http://localhost:8000/api/v1/budget-tiers/check-expense" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"amount": 5000.0, "category": "entertainment"}'

# Step 2: If affordable, proceed with transaction
# If not, check reserve availability
curl "http://localhost:8000/api/v1/reserves/status" \
  -H "Authorization: Bearer $TOKEN"
```

### 2. Allocate Surplus Income

```bash
# Step 1: Get current tier
curl "http://localhost:8000/api/v1/budget-tiers/current" \
  -H "Authorization: Bearer $TOKEN"

# Step 2: If surplus detected, get recommendations
curl "http://localhost:8000/api/v1/reserves/recommendations?available_amount=10000" \
  -H "Authorization: Bearer $TOKEN"

# Step 3: Allocate based on recommendations
curl -X POST "http://localhost:8000/api/v1/reserves/allocate" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"layer": "short_term_buffer", "amount": 6000.0}'
```

### 3. Monthly Financial Review

```bash
# Get tier analytics
curl "http://localhost:8000/api/v1/budget-tiers/analytics" \
  -H "Authorization: Bearer $TOKEN"

# Get reserve status
curl "http://localhost:8000/api/v1/reserves/status" \
  -H "Authorization: Bearer $TOKEN"

# Get tier forecast
curl "http://localhost:8000/api/v1/budget-tiers/forecast?months_ahead=3" \
  -H "Authorization: Bearer $TOKEN"
```

---

## 🔔 Webhook Events (Future)

Subscribe to real-time events:

- `tier.changed` - Budget tier transition
- `reserve.milestone` - Reserve layer completed
- `shortfall.detected` - Income shortfall alert
- `surplus.detected` - Surplus income alert

---

## 🚨 Error Responses

### 400 Bad Request
```json
{
  "detail": "Invalid layer: invalid_layer. Must be one of: immediate_access, short_term_buffer, stability_fund, opportunity_fund"
}
```

### 401 Unauthorized
```json
{
  "detail": "Could not validate credentials"
}
```

### 404 Not Found
```json
{
  "detail": "User not found"
}
```

### 500 Internal Server Error
```json
{
  "detail": "Failed to retrieve reserve status: Database connection error"
}
```

---

## 📊 Rate Limits

- **Free Tier**: 100 requests/hour
- **Premium Tier**: 1000 requests/hour

---

**Interactive Documentation**: Visit `/docs` for Swagger UI
