from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
from typing import List
from couchbase.cluster import Cluster
from couchbase.auth import PasswordAuthenticator
from couchbase.options import ClusterOptions, QueryOptions
from dotenv import load_dotenv
from datetime import timedelta

import logging
import time
import os
from typing import List


# ---------------------------------------------------------
# Logging Configuration
# ---------------------------------------------------------

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)

logger = logging.getLogger("vector-search-service")


# ---------------------------------------------------------
# Load environment variables
# ---------------------------------------------------------
load_dotenv()

CB_CONN_STR = os.getenv("CB_CONN_STR")
CB_USERNAME = os.getenv("CB_USERNAME")
CB_PASSWORD = os.getenv("CB_PASSWORD")
CB_BUCKET = "manufacturing"
CB_SCOPE = "catalog"
CB_COLLECTION = "vectors"

if not all([CB_CONN_STR, CB_USERNAME, CB_PASSWORD]):
    logger.error("Missing Couchbase connection environment variables")
    raise RuntimeError("Couchbase configuration incomplete")


# ---------------------------------------------------------
# FastAPI initialization
# ---------------------------------------------------------

app = FastAPI(title="Vector Search Service")


# ---------------------------------------------------------
# Couchbase connection (singleton)
# ---------------------------------------------------------

try:
    logger.info("Initializing Couchbase cluster connection")
    auth = PasswordAuthenticator(CB_USERNAME, CB_PASSWORD)
    cluster = Cluster(CB_CONN_STR, ClusterOptions(auth))
    cluster.wait_until_ready(timedelta(seconds=30))

    bucket = cluster.bucket(CB_BUCKET)
    scope = bucket.scope(CB_SCOPE)
    logger.info("Couchbase connection initialized successfully")
except Exception as e:
    logger.exception("Failed to initialize Couchbase connection")
    raise e


# ---------------------------------------------------------
# Request model
# ---------------------------------------------------------

class VectorSearchRequest(BaseModel):
    embedding: List[float]
    limit: int = 5
    centroids: int = 1
    rerank: bool = True
    top_n_scan: int = 5


# ---------------------------------------------------------
# Middleware: request logging
# ---------------------------------------------------------

@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    logger.info("Incoming request %s %s", request.method, request.url.path)

    try:
        response = await call_next(request)
        duration_ms = (time.time() - start_time) * 1000
        logger.info(
            "Request completed %s %s | status=%s | duration=%.2fms",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms
        )
        return response
    except Exception:
        logger.exception("Unhandled exception during request processing")
        raise


# ---------------------------------------------------------
# API Endpoint
# ---------------------------------------------------------

@app.post("/vector_search")
def vector_search(request: VectorSearchRequest):
    if not request.embedding:
        logger.warning("Vector search called with empty embedding")
        raise HTTPException(status_code=400, detail="Embedding vector is required")

    logger.info(
        "Vector search request | dim=%d | limit=%d | centroids=%d | rerank=%s",
        len(request.embedding),
        request.limit,
        request.centroids,
        request.rerank
    )

    query = f"""
    SELECT
        META(v).id AS id,
        v.sku,
        v.type,
        APPROX_VECTOR_DISTANCE(
            v.embedding,
            $vector,
            "COSINE",
            $centroids,
            $rerank,
            $topNScan
        ) AS distance
    FROM `{CB_BUCKET}`.`{CB_SCOPE}`.`{CB_COLLECTION}` AS v
    WHERE v.type = "appliance"
    ORDER BY distance
    LIMIT $limit;
    """

    try:
        start = time.time()

        result = cluster.query(
            query,
            QueryOptions(
                named_parameters={
                    "vector": request.embedding,
                    "limit": request.limit,
                    "centroids": request.centroids,
                    "rerank": request.rerank,
                    "topNScan": request.top_n_scan
                }
            )
        )

        rows = [row for row in result.rows()]
        elapsed_ms = (time.time() - start) * 1000

        logger.info(
            "Vector search successful | results=%d | query_time=%.2fms",
            len(rows),
            elapsed_ms
        )

        return {
            "count": len(rows),
            "results": rows,
            "query_time_ms": round(elapsed_ms, 2)
        }

    except Exception as e:
        logger.exception("Vector search query failed")
        raise HTTPException(status_code=500, detail="Vector search query failed")


# ---------------------------------------------------------
# Health check
# ---------------------------------------------------------

@app.get("/health")
def health():
    logger.debug("Health check requested")
    return {"status": "ok"}
