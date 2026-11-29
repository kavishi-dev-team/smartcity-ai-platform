"""Prometheus observability middleware, custom Smart City domain metrics, and /metrics endpoint."""

from __future__ import annotations

import re
import time
from typing import Callable

from fastapi import FastAPI, Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    Info,
    generate_latest,
)
from sqlalchemy import func, select, text

from app.core.config import settings
from app.db.session import SessionLocal

# ---------------------------------------------------------------------------
# Application Metadata Info Metric
# ---------------------------------------------------------------------------
APP_INFO = Info(
    "smartcity_app",
    "Smart City AI Platform application build and environment metadata",
)
APP_INFO.info(
    {
        "app_name": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "version": "1.0.0",
    }
)

# ---------------------------------------------------------------------------
# HTTP RED Metrics (Requests, Errors, Duration + Saturation)
# ---------------------------------------------------------------------------
HTTP_REQUESTS_TOTAL = Counter(
    "smartcity_http_requests_total",
    "Total number of HTTP requests processed by the Smart City API",
    ["method", "handler", "status"],
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "smartcity_http_request_duration_seconds",
    "HTTP request latency in seconds across Smart City API endpoints",
    ["method", "handler"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

HTTP_REQUESTS_IN_PROGRESS = Gauge(
    "smartcity_http_requests_in_progress",
    "Number of HTTP requests currently in flight",
    ["method"],
)

HTTP_EXCEPTIONS_TOTAL = Counter(
    "smartcity_http_exceptions_total",
    "Total number of unhandled exceptions raised during HTTP request processing",
    ["method", "handler", "exception_type"],
)

# ---------------------------------------------------------------------------
# Database & Smart City Urban Domain Gauges
# ---------------------------------------------------------------------------
DB_UP = Gauge(
    "smartcity_db_up",
    "Whether the MySQL database connection is healthy (1 = up, 0 = down)",
)

DB_PING_SECONDS = Gauge(
    "smartcity_db_ping_seconds",
    "Round-trip latency of a MySQL SELECT 1 health query in seconds",
)

ISSUES_TOTAL = Gauge(
    "smartcity_issues_total",
    "Current active citizen issues grouped by urban category, status, and priority",
    ["category", "status", "priority"],
)

USERS_TOTAL = Gauge(
    "smartcity_users_total",
    "Registered platform accounts grouped by RBAC role and active state",
    ["role", "active"],
)

DEPARTMENTS_TOTAL = Gauge(
    "smartcity_departments_total",
    "Total number of municipal departments configured in the platform",
)

SAFETY_ALERTS_ACTIVE_TOTAL = Gauge(
    "smartcity_safety_alerts_active_total",
    "Number of currently active municipal safety alerts grouped by severity",
    ["severity"],
)

AI_ANALYSES_TOTAL = Gauge(
    "smartcity_ai_analyses_total",
    "Total number of AI issue triage and severity analyses performed",
)

ISSUE_CLUSTERS_TOTAL = Gauge(
    "smartcity_issue_clusters_total",
    "Number of neighborhood complaint clusters grouped by cluster status",
    ["status"],
)

CITY_AQI_GAUGE = Gauge(
    "smartcity_city_aqi",
    "Live Sri Lanka city US Air Quality Index (AQI) from Open-Meteo CAMS cache",
    ["area", "province", "category"],
)

_NUMERIC_SEGMENT_RE = re.compile(r"/\d+(?=/|$)")
_LAST_DOMAIN_REFRESH_TS: float = 0.0
_DOMAIN_REFRESH_TTL_SECONDS: float = 15.0


def _resolve_handler_label(request: Request) -> str:
    """Return low-cardinality route path template for a Starlette/FastAPI request."""
    route = request.scope.get("route")
    route_path = getattr(route, "path", None)
    if route_path:
        return route_path
    raw_path = request.url.path or "/"
    return _NUMERIC_SEGMENT_RE.sub("/{id}", raw_path)


def refresh_domain_metrics(force: bool = False) -> None:
    """Refresh database connectivity and Smart City domain gauges (cached for 15s)."""
    global _LAST_DOMAIN_REFRESH_TS
    now = time.monotonic()
    if not force and _LAST_DOMAIN_REFRESH_TS > 0 and (now - _LAST_DOMAIN_REFRESH_TS) < _DOMAIN_REFRESH_TTL_SECONDS:
        return

    _LAST_DOMAIN_REFRESH_TS = now

    # 1. Export cached Sri Lanka live AQI telemetry if loaded in memory
    try:
        from app.services import air_quality_service

        cached_aqi = getattr(air_quality_service, "_LIVE_CACHE", None) or []
        if cached_aqi:
            CITY_AQI_GAUGE.clear()
            for reading in cached_aqi:
                CITY_AQI_GAUGE.labels(
                    area=str(reading.area),
                    province=str(reading.province or "Unknown"),
                    category=str(reading.category or "Unknown"),
                ).set(float(reading.aqi))
    except Exception:
        pass

    # 2. Query MySQL health & domain aggregates
    db = SessionLocal()
    try:
        t0 = time.perf_counter()
        db.execute(text("SELECT 1"))
        DB_PING_SECONDS.set(time.perf_counter() - t0)
        DB_UP.set(1)

        from app.models.ai_analysis import AIAnalysis
        from app.models.department import Department
        from app.models.issue import Issue
        from app.models.issue_cluster import IssueCluster
        from app.models.safety_alert import SafetyAlert
        from app.models.user import User

        # Issues grouped by category, status, priority
        issue_rows = db.execute(
            select(
                Issue.category,
                Issue.status,
                Issue.priority,
                func.count(Issue.id),
            )
            .where(Issue.is_active.is_(True))
            .group_by(Issue.category, Issue.status, Issue.priority)
        ).all()
        ISSUES_TOTAL.clear()
        for category, status_val, priority, count in issue_rows:
            ISSUES_TOTAL.labels(
                category=str(category or "general").lower(),
                status=str(status_val or "reported").lower(),
                priority=str(priority or "medium").lower(),
            ).set(float(count))

        # Users grouped by RBAC role & active flag
        user_rows = db.execute(
            select(User.role, User.is_active, func.count(User.id)).group_by(
                User.role, User.is_active
            )
        ).all()
        USERS_TOTAL.clear()
        for role, is_active, count in user_rows:
            USERS_TOTAL.labels(
                role=str(role or "CITIZEN").upper(),
                active="true" if is_active else "false",
            ).set(float(count))

        # Departments total
        dept_count = db.scalar(select(func.count(Department.id))) or 0
        DEPARTMENTS_TOTAL.set(float(dept_count))

        # Active safety alerts by severity
        alert_rows = db.execute(
            select(SafetyAlert.severity, func.count(SafetyAlert.id))
            .where(SafetyAlert.is_active.is_(True))
            .group_by(SafetyAlert.severity)
        ).all()
        SAFETY_ALERTS_ACTIVE_TOTAL.clear()
        for severity, count in alert_rows:
            SAFETY_ALERTS_ACTIVE_TOTAL.labels(
                severity=str(severity or "medium").lower()
            ).set(float(count))

        # AI triage analyses count
        ai_count = db.scalar(select(func.count(AIAnalysis.id))) or 0
        AI_ANALYSES_TOTAL.set(float(ai_count))

        # Complaint clusters by status
        cluster_rows = db.execute(
            select(IssueCluster.status, func.count(IssueCluster.id)).group_by(
                IssueCluster.status
            )
        ).all()
        ISSUE_CLUSTERS_TOTAL.clear()
        for status_val, count in cluster_rows:
            ISSUE_CLUSTERS_TOTAL.labels(
                status=str(status_val or "active").lower()
            ).set(float(count))

    except Exception:
        DB_UP.set(0)
    finally:
        db.close()


def setup_prometheus_metrics(app: FastAPI) -> None:
    """Attach HTTP RED instrumentation middleware and expose GET /metrics on the FastAPI app."""

    @app.middleware("http")
    async def prometheus_http_middleware(request: Request, call_next: Callable) -> Response:
        if request.url.path == "/metrics":
            return await call_next(request)

        method = request.method
        HTTP_REQUESTS_IN_PROGRESS.labels(method=method).inc()
        start_time = time.perf_counter()
        status_code = 500

        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        except Exception as exc:
            handler = _resolve_handler_label(request)
            HTTP_EXCEPTIONS_TOTAL.labels(
                method=method,
                handler=handler,
                exception_type=type(exc).__name__,
            ).inc()
            raise
        finally:
            duration = time.perf_counter() - start_time
            handler = _resolve_handler_label(request)
            HTTP_REQUEST_DURATION_SECONDS.labels(
                method=method,
                handler=handler,
            ).observe(duration)
            HTTP_REQUESTS_TOTAL.labels(
                method=method,
                handler=handler,
                status=str(status_code),
            ).inc()
            HTTP_REQUESTS_IN_PROGRESS.labels(method=method).dec()

    @app.get("/metrics", tags=["Monitoring"], summary="Prometheus Metrics Scrape Endpoint")
    def metrics_endpoint() -> Response:
        refresh_domain_metrics()
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
