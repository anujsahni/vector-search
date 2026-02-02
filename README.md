# Vector Search Service

This service provides a **hyperscaler-style vector search API** backed by **Couchbase Capella**.  
It allows users to submit an **embedding vector** and retrieve the **closest matching items** from a Couchbase collection using **approximate vector search**.


## Overview

The Vector Search Service enables similarity search over image embeddings stored in Couchbase.  
When an embedding vector is passed to the API, the service performs a vector match and returns the **top closest results**.

- Backend: **Couchbase Capella**
- API Framework: **FastAPI**
- Query Engine: **N1QL**
- Search Method: **Approximate Vector Search**


## Data Source

All vector searches are performed against the following Couchbase collection: `manufacturing.catalog.vectors`

This collection stores **image embeddings** for:
- Components
- Appliances

The vector field used for similarity matching is:`embedding`


## How It Works

1. Client sends an embedding vector to the API
2. The service executes a N1QL query using `APPROX_VECTOR_DISTANCE`
3. Vectors are compared using **cosine similarity**
4. Top matching vectors are returned, ordered by distance


## API Documentation

FastAPI automatically generates interactive API documentation.

Once the service is running, open: http://localhost:8000/docs


The documentation shows:
- Required inputs (embedding vector)
- Optional tuning parameters (limit, centroids, rerank, etc.)
- Request and response schemas


## Start the Service Locally

### Prerequisites

- Python 3.9+
- Couchbase Capella cluster
- Valid Couchbase credentials
- Required environment variables configured

### Start the Service Locally

```bash
uvicorn py.searchsvc:app --host 0.0.0.0 --port 8000 --reload
```

The API can be explored interactively at:

```bash
http://localhost:8000/docs

```

### Example cURL Request

```bash
curl -X POST http://127.0.0.1:8000/vector_search \
     -H "Content-Type: application/json" \
     -d '{
           "embedding": [
             -0.93505859375,
              0.64697265625,
              0.82177734375,
              0.12345,
              0.6789
           ]
         }'
```

### Example response

```bash

{
  "count": 5,
  "results": [
    {
      "id": "vector::123",
      "sku": "SKU-001",
      "type": "appliance",
      "distance": 0.0123
    }
  ],
  "query_time_ms": 42.31
}

```
You can now parse the json and extract.

## How to Auto Start on Boot

Let's talk about how to configure your FastAPI vector search service to start automatically when the EC2 instance boots, using **systemd**.

### a. Copy the systemd service file

Save the service definition you provided as a file:
```bash
  sudo vi /etc/systemd/system/vector-search.service
```

Paste the contents:

```bash
[Unit]
Description=FastAPI Image Service
After=network.target

[Service]
User=ec2-user
Group=ec2-user
WorkingDirectory=/home/ec2-user/demo/vector-search
Environment="CB_USERNAME=users"
Environment="CB_PASSWORD=password"
Environment="CB_CONN_STR=couchbases://cb.xxx.cloud.couchbase.com"
ExecStart=/usr/bin/python3 -m uvicorn py.searchsvc:app --host 0.0.0.0 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
```

Save and exit.

### b. Reload systemd to apply the new service
```bash
sudo systemctl daemon-reload
```

### c. Enable the service to start on boot
```bash
sudo systemctl enable vector-search.service
```
### d. Start the service immediately
```bash
sudo systemctl start vector-search.service
```
### e. Check service status

```bash
sudo systemctl status vector-search.service
```

You should see something like:

```
● vectorsearch.service - FastAPI Image Service
     Loaded: loaded (/etc/systemd/system/vectorsearch.service; enabled; preset: disabled)
     Active: active (running) since Sat 2026-01-10 00:46:51 UTC; 2s ago
   Main PID: 4448 (python3)
      Tasks: 3 (limit: 4574)
     Memory: 36.8M
        CPU: 530ms
     CGroup: /system.slice/vectorsearch.service
             └─4448 /usr/bin/python3 -m uvicorn py.searchsvc:app --host 0.0.0.0 --port 8000
```
### f. Optional: View logs in real-time

```bash
journalctl -u vector-search.service -f
```

This is handy for debugging startup errors.
