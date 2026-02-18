# Curl Commands for HS Code Classification API

This document contains curl commands to test all available API endpoints.

## Prerequisites

Make sure the API server is running on `http://localhost:8000` (default FastAPI port).

To start the server:
```bash
python main.py
```

## Available Endpoints

### 1. Root Endpoint (GET /)
Get API information and available endpoints.

```bash
curl -X GET "http://localhost:8000/" \
  -H "Accept: application/json"
```

### 2. Health Check (GET /health)
Check API status and model loading status.

```bash
curl -X GET "http://localhost:8000/health" \
  -H "Accept: application/json"
```

### 3. Get HS Codes (GET /hs-codes)
Get list of all available HS codes.

```bash
curl -X GET "http://localhost:8000/hs-codes" \
  -H "Accept: application/json"
```

### 4. Classify Text (POST /classify)
Classify product description text and get top 5 most likely HS codes.

#### Basic classification example:
```bash
curl -X POST "http://localhost:8000/classify" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json" \
  -d '{
    "text": "Ферритовая бусина (10000 шт) Ferrite Beads (10000 pcs) EU сердечники ферритовые"
  }'
```

#### More classification examples:

**Electronics:**
```bash
curl -X POST "http://localhost:8000/classify" \
     -H "Content-Type: application/json" \
     -d '{"text": "Память оперативная Samsung DDR4 16GB  RDIMM 3200 1.2V SR"}'
```