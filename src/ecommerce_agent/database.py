from __future__ import annotations

import base64
import binascii
import json
import math
import re
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Iterator

from .traffic_source_identity import LEGACY_UNSCOPED_CONNECTOR_ID


SESSION_SOURCE_TYPES = {"api", "channel", "simulation", "evaluation"}
SESSION_SCOPES = {"operational", "simulation", "evaluation", "all"}


def session_scope_condition(scope: str, alias: str = "s") -> str:
    if scope not in SESSION_SCOPES:
        raise ValueError("invalid session scope")
    if scope == "operational":
        return f"{alias}.source_type NOT IN ('simulation','evaluation')"
    if scope == "simulation":
        return f"{alias}.source_type='simulation'"
    if scope == "evaluation":
        return f"{alias}.source_type='evaluation'"
    return "1=1"


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


class SessionScopeError(ValueError):
    def __init__(self, message: str, *, code: str = "session_scope_error"):
        super().__init__(message)
        self.code = code


class Database:
    # 占号裁定（负责人 08-13）：v31 归 PR #11、v32 归 F-322/负责人分支（均已合入
    # main）、v33 归 knowledge/retrieval、v34 归 M7-R WP1 readonly data、
    # v35 归 M7-R WP3 product identity；v36 已由 M9-R 预留，v37 归电商仓储主数据。
    # 防同名方法静默覆盖事故，见 CONTRIBUTING「Schema 版本号占用登记」。
    SCHEMA_VERSION = 37

    def __init__(self, path: Path):
        self.path = path
        self._write_lock = threading.RLock()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=20)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA busy_timeout = 20000")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._write_lock, self.connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL
                )
                """
            )
            applied = {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}
            legacy_v1 = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='knowledge'"
            ).fetchone()
            if 1 not in applied:
                if legacy_v1 is None:
                    self._apply_v1(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (1, ?)", (utc_now(),))
            if 2 not in applied:
                self._apply_v2(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (2, ?)", (utc_now(),))
            if 3 not in applied:
                self._apply_v3(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (3, ?)", (utc_now(),))
            if 4 not in applied:
                self._apply_v4(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (4, ?)", (utc_now(),))
            if 5 not in applied:
                self._apply_v5(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (5, ?)", (utc_now(),))
            if 6 not in applied:
                self._apply_v6(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (6, ?)", (utc_now(),))
            if 7 not in applied:
                self._apply_v7(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (7, ?)", (utc_now(),))
            if 8 not in applied:
                self._apply_v8(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (8, ?)", (utc_now(),))
            if 9 not in applied:
                self._apply_v9(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (9, ?)", (utc_now(),))
            if 10 not in applied:
                self._apply_v10(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (10, ?)", (utc_now(),))
            if 11 not in applied:
                self._apply_v11(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (11, ?)", (utc_now(),))
            if 12 not in applied:
                self._apply_v12(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (12, ?)", (utc_now(),))
            if 13 not in applied:
                self._apply_v13(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (13, ?)", (utc_now(),))
            if 14 not in applied:
                self._apply_v14(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (14, ?)", (utc_now(),))
            if 15 not in applied:
                self._apply_v15(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (15, ?)", (utc_now(),))
            if 16 not in applied:
                self._apply_v16(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (16, ?)", (utc_now(),))
            if 17 not in applied:
                self._apply_v17(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (17, ?)", (utc_now(),))
            if 18 not in applied:
                self._apply_v18(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (18, ?)", (utc_now(),))
            if 19 not in applied:
                self._apply_v19(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (19, ?)", (utc_now(),))
            if 20 not in applied:
                self._apply_v20(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (20, ?)", (utc_now(),))
            if 21 not in applied:
                self._apply_v21(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (21, ?)", (utc_now(),))
            if 22 not in applied:
                self._apply_v22(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (22, ?)", (utc_now(),))
            if 23 not in applied:
                self._apply_v23(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (23, ?)", (utc_now(),))
            if 24 not in applied:
                self._apply_v24(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (24, ?)", (utc_now(),))
            if 25 not in applied:
                self._apply_v25(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (25, ?)", (utc_now(),))
            if 26 not in applied:
                self._apply_v26(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (26, ?)", (utc_now(),))
            if 27 not in applied:
                self._apply_v27(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (27, ?)", (utc_now(),))
            if 28 not in applied:
                self._apply_v28(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (28, ?)", (utc_now(),))
            if 29 not in applied:
                self._apply_v29(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (29, ?)", (utc_now(),))
            if 30 not in applied:
                self._apply_v30(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (30, ?)", (utc_now(),))
            if 31 not in applied:
                self._apply_v31(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (31, ?)", (utc_now(),))
            # MERGE-GATE PR-11: 当前线有 v32+v33+v34+v35、没有 _apply_v31。
            # 合 PR #11 时必须补上 if 31 / _apply_v31（workspace 表），
            # 并保留下面四块；不得回退 SCHEMA_VERSION 或覆盖 v32-v35。
            if 32 not in applied:
                self._apply_v32(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (32, ?)", (utc_now(),))
            if 33 not in applied:
                self._apply_v33(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (33, ?)", (utc_now(),))
            if 34 not in applied:
                self._apply_v34(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (34, ?)", (utc_now(),))
            if 35 not in applied:
                self._apply_v35(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (35, ?)", (utc_now(),))
            if 37 not in applied:
                self._apply_v37(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (37, ?)", (utc_now(),))
            conn.execute(f"PRAGMA user_version = {self.SCHEMA_VERSION}")
            self._validate_schema(conn)

    @staticmethod
    def _apply_v1(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS knowledge (
                id TEXT PRIMARY KEY,
                category TEXT NOT NULL,
                intent TEXT NOT NULL,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                keywords TEXT NOT NULL DEFAULT '',
                search_text TEXT NOT NULL,
                embedding BLOB NOT NULL,
                risk_level TEXT NOT NULL DEFAULT 'low',
                source TEXT NOT NULL,
                version INTEGER NOT NULL DEFAULT 1,
                status TEXT NOT NULL CHECK(status IN ('active','candidate','retired')),
                effective_from TEXT NOT NULL,
                effective_to TEXT,
                approved_by TEXT,
                checksum TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_knowledge_status_intent
                ON knowledge(status, intent);

            CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(
                doc_id UNINDEXED,
                search_text,
                tokenize='unicode61'
            );

            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                trace_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user','assistant')),
                content TEXT NOT NULL,
                intent TEXT,
                risk_level TEXT,
                route_reason TEXT,
                sources_json TEXT NOT NULL DEFAULT '[]',
                model_fallback INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_messages_session_time
                ON messages(session_id, created_at DESC);

            CREATE TABLE IF NOT EXISTS feedback (
                id TEXT PRIMARY KEY,
                message_id TEXT NOT NULL REFERENCES messages(id),
                rating INTEGER NOT NULL CHECK(rating IN (-1, 1)),
                corrected_answer TEXT,
                note TEXT,
                submitted_by TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS evolution_candidates (
                id TEXT PRIMARY KEY,
                feedback_id TEXT NOT NULL REFERENCES feedback(id),
                question TEXT NOT NULL,
                proposed_answer TEXT NOT NULL,
                intent TEXT NOT NULL,
                source_message_id TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('pending','evaluated','approved','rejected')),
                gate_passed INTEGER,
                gate_report_json TEXT,
                resulting_knowledge_id TEXT,
                created_at TEXT NOT NULL,
                decided_at TEXT,
                decided_by TEXT,
                decision_note TEXT
            );

            CREATE TABLE IF NOT EXISTS evolution_runs (
                id TEXT PRIMARY KEY,
                candidate_id TEXT NOT NULL REFERENCES evolution_candidates(id),
                passed INTEGER NOT NULL,
                report_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_log (
                id TEXT PRIMARY KEY,
                event_type TEXT NOT NULL,
                actor TEXT NOT NULL,
                subject_id TEXT,
                detail_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )

    @classmethod
    def _apply_v2(cls, conn: sqlite3.Connection) -> None:
        cls._ensure_column(conn, "messages", "tenant_id", "TEXT")
        cls._ensure_column(conn, "messages", "client_id", "TEXT")
        cls._ensure_column(conn, "messages", "redacted", "INTEGER NOT NULL DEFAULT 0")
        cls._ensure_column(conn, "audit_log", "tenant_id", "TEXT")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS api_clients (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                name TEXT NOT NULL,
                key_salt BLOB NOT NULL,
                key_hash BLOB NOT NULL,
                key_iterations INTEGER NOT NULL,
                can_supply_order_context INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL CHECK(status IN ('active','disabled')),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_api_clients_tenant_status
                ON api_clients(tenant_id, status);

            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                external_session_id TEXT NOT NULL,
                subject_hash TEXT NOT NULL,
                client_id TEXT NOT NULL REFERENCES api_clients(id),
                status TEXT NOT NULL CHECK(status IN ('active','closed')),
                created_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL,
                UNIQUE(tenant_id, external_session_id)
            );
            CREATE INDEX IF NOT EXISTS idx_sessions_tenant_subject
                ON sessions(tenant_id, subject_hash, last_seen_at DESC);

            CREATE TABLE IF NOT EXISTS handoff_tasks (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                session_id TEXT NOT NULL REFERENCES sessions(id),
                message_id TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL CHECK(status IN (
                    'proposed','accepted','working','input_required','review',
                    'completed','failed','canceled'
                )),
                reason TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                assigned_to TEXT,
                version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_handoffs_tenant_status_time
                ON handoff_tasks(tenant_id, status, created_at DESC);

            CREATE TABLE IF NOT EXISTS request_metrics (
                trace_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                intent TEXT NOT NULL,
                route_reason TEXT NOT NULL,
                success INTEGER NOT NULL,
                model_fallback INTEGER NOT NULL,
                requires_human INTEGER NOT NULL,
                duration_ms REAL NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_metrics_tenant_time
                ON request_metrics(tenant_id, created_at DESC);

            CREATE TABLE IF NOT EXISTS retention_runs (
                id TEXT PRIMARY KEY,
                actor TEXT NOT NULL,
                detail_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )

    @classmethod
    def _apply_v3(cls, conn: sqlite3.Connection) -> None:
        cls._ensure_column(conn, "api_clients", "role", "TEXT NOT NULL DEFAULT 'client'")
        cls._ensure_column(conn, "feedback", "tenant_id", "TEXT")
        cls._ensure_column(conn, "evolution_candidates", "tenant_id", "TEXT")
        cls._ensure_column(conn, "evolution_runs", "tenant_id", "TEXT")
        conn.executescript(
            """
            DROP INDEX IF EXISTS idx_handoffs_tenant_status_time;
            ALTER TABLE handoff_tasks RENAME TO handoff_tasks_v2;

            CREATE TABLE handoff_tasks (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                session_id TEXT NOT NULL REFERENCES sessions(id),
                message_id TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL CHECK(status IN (
                    'proposed','accepted','rejected','working','input_required','review',
                    'completed','failed','canceled'
                )),
                reason TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                acceptance_criteria TEXT NOT NULL,
                assigned_to TEXT,
                deadline_at TEXT,
                max_retries INTEGER NOT NULL DEFAULT 0,
                retry_count INTEGER NOT NULL DEFAULT 0,
                version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT
            );

            INSERT INTO handoff_tasks(
                id, tenant_id, session_id, message_id, status, reason, payload_json,
                acceptance_criteria, assigned_to, deadline_at, max_retries, retry_count,
                version, created_at, updated_at, completed_at
            )
            SELECT
                id, tenant_id, session_id, message_id, status, reason, payload_json,
                '人工核对问题、记录处理结果并完成复核', assigned_to, NULL, 0, 0,
                version, created_at, updated_at, completed_at
            FROM handoff_tasks_v2;

            DROP TABLE handoff_tasks_v2;
            CREATE INDEX idx_handoffs_tenant_status_time
                ON handoff_tasks(tenant_id, status, created_at DESC);
            """
        )

    @classmethod
    def _apply_v4(cls, conn: sqlite3.Connection) -> None:
        cls._ensure_column(conn, "knowledge", "tenant_id", "TEXT")
        cls._ensure_column(conn, "feedback", "evidence_source", "TEXT")
        cls._ensure_column(conn, "evolution_candidates", "evidence_source", "TEXT")
        conn.executescript(
            """
            CREATE INDEX IF NOT EXISTS idx_knowledge_tenant_status_intent
                ON knowledge(tenant_id, status, intent, effective_from);
            CREATE INDEX IF NOT EXISTS idx_evolution_candidates_tenant_status
                ON evolution_candidates(tenant_id, status, created_at DESC);
            """
        )

    @staticmethod
    def _apply_v5(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS platform_connections (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                platform TEXT NOT NULL,
                shop_id TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('pending','authorized','disabled','error')),
                account_id TEXT,
                account_nick TEXT,
                credential_ciphertext TEXT,
                token_expires_at TEXT,
                metadata_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, platform, shop_id)
            );
            CREATE INDEX IF NOT EXISTS idx_platform_connections_lookup
                ON platform_connections(platform, status, shop_id);

            CREATE TABLE IF NOT EXISTS platform_oauth_states (
                state_hash TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                platform TEXT NOT NULL,
                shop_id TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                used_at TEXT,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_platform_oauth_states_expiry
                ON platform_oauth_states(platform, expires_at);

            CREATE TABLE IF NOT EXISTS channel_conversations (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                platform TEXT NOT NULL,
                shop_id TEXT NOT NULL,
                external_conversation_id TEXT NOT NULL,
                buyer_hash TEXT NOT NULL,
                buyer_nick_masked TEXT,
                owner_mode TEXT NOT NULL CHECK(owner_mode IN ('bot','human','paused')),
                assigned_to TEXT,
                version INTEGER NOT NULL DEFAULT 1,
                last_event_id TEXT,
                last_message_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, platform, shop_id, external_conversation_id)
            );
            CREATE INDEX IF NOT EXISTS idx_channel_conversations_owner
                ON channel_conversations(tenant_id, platform, owner_mode, updated_at DESC);

            CREATE TABLE IF NOT EXISTS channel_events (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                platform TEXT NOT NULL,
                shop_id TEXT NOT NULL,
                conversation_id TEXT NOT NULL REFERENCES channel_conversations(id),
                external_event_id TEXT NOT NULL,
                direction TEXT NOT NULL CHECK(direction IN ('inbound','outbound')),
                message_type TEXT NOT NULL,
                content_redacted TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                routing_ciphertext TEXT,
                request_id TEXT,
                action_mode TEXT,
                status TEXT NOT NULL CHECK(status IN ('received','queued','sent','failed','ignored')),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, platform, shop_id, external_event_id, direction)
            );
            CREATE INDEX IF NOT EXISTS idx_channel_events_conversation
                ON channel_events(conversation_id, created_at DESC);

            CREATE TABLE IF NOT EXISTS channel_outbox (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                conversation_id TEXT NOT NULL REFERENCES channel_conversations(id),
                event_id TEXT REFERENCES channel_events(id),
                idempotency_key TEXT NOT NULL,
                content_redacted TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('queued','sending','sent','failed')),
                attempt_count INTEGER NOT NULL DEFAULT 0,
                platform_result_json TEXT,
                last_error TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, idempotency_key)
            );
            CREATE INDEX IF NOT EXISTS idx_channel_outbox_status
                ON channel_outbox(tenant_id, status, created_at);
            """
        )

    @staticmethod
    def _apply_v6(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS inventory_balances (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                connector_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                warehouse_id TEXT NOT NULL,
                sku_id TEXT NOT NULL,
                on_hand TEXT NOT NULL,
                reserved TEXT NOT NULL,
                inbound TEXT NOT NULL,
                average_daily_sales TEXT NOT NULL,
                source_id TEXT,
                source_updated_at TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, connector_id, store_id, warehouse_id, sku_id)
            );
            CREATE INDEX IF NOT EXISTS idx_inventory_balances_lookup
                ON inventory_balances(tenant_id, store_id, sku_id, warehouse_id);

            CREATE TABLE IF NOT EXISTS competitor_observations (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                connector_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                subject_sku TEXT NOT NULL,
                competitor_name TEXT NOT NULL,
                competitor_sku TEXT NOT NULL,
                subject_price TEXT NOT NULL,
                competitor_price TEXT NOT NULL,
                currency TEXT NOT NULL,
                source_type TEXT NOT NULL CHECK(source_type IN (
                    'authorized_api','licensed_provider','manual','file_import','virtual'
                )),
                source_ref TEXT NOT NULL,
                is_estimate INTEGER NOT NULL,
                observed_at TEXT NOT NULL,
                source_id TEXT,
                created_at TEXT NOT NULL,
                UNIQUE(
                    tenant_id, connector_id, store_id, subject_sku,
                    competitor_sku, observed_at
                )
            );
            CREATE INDEX IF NOT EXISTS idx_competitor_observations_lookup
                ON competitor_observations(tenant_id, subject_sku, observed_at DESC);

            CREATE TABLE IF NOT EXISTS connector_sync_runs (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                connector_id TEXT NOT NULL,
                resource TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('running','succeeded','failed')),
                cursor_before TEXT,
                cursor_after TEXT,
                items_received INTEGER NOT NULL DEFAULT 0,
                items_applied INTEGER NOT NULL DEFAULT 0,
                data_as_of TEXT,
                error TEXT,
                created_at TEXT NOT NULL,
                completed_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_connector_sync_runs_status
                ON connector_sync_runs(tenant_id, connector_id, status, created_at DESC);
            """
        )

    @staticmethod
    def _apply_v7(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS catalog_items (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                connector_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                item_id TEXT NOT NULL,
                sku_id TEXT NOT NULL,
                title TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('draft','active','inactive','deleted')),
                sale_price TEXT NOT NULL,
                currency TEXT NOT NULL,
                attributes_json TEXT NOT NULL,
                source_id TEXT,
                source_updated_at TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, connector_id, store_id, sku_id)
            );
            CREATE INDEX IF NOT EXISTS idx_catalog_items_lookup
                ON catalog_items(tenant_id, store_id, sku_id, status);

            CREATE TABLE IF NOT EXISTS commerce_orders (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                connector_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                external_order_id TEXT NOT NULL,
                order_status TEXT NOT NULL,
                payment_status TEXT NOT NULL,
                currency TEXT NOT NULL,
                total_amount TEXT NOT NULL,
                placed_at TEXT NOT NULL,
                buyer_ref_hash TEXT,
                source_id TEXT,
                source_updated_at TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, connector_id, store_id, external_order_id)
            );
            CREATE INDEX IF NOT EXISTS idx_commerce_orders_lookup
                ON commerce_orders(tenant_id, store_id, external_order_id, order_status);
            CREATE INDEX IF NOT EXISTS idx_commerce_orders_time
                ON commerce_orders(tenant_id, placed_at DESC);

            CREATE TABLE IF NOT EXISTS commerce_order_lines (
                id TEXT PRIMARY KEY,
                order_id TEXT NOT NULL REFERENCES commerce_orders(id) ON DELETE CASCADE,
                external_line_id TEXT NOT NULL,
                sku_id TEXT NOT NULL,
                title TEXT NOT NULL,
                quantity INTEGER NOT NULL CHECK(quantity > 0),
                unit_price TEXT NOT NULL,
                UNIQUE(order_id, external_line_id)
            );
            CREATE INDEX IF NOT EXISTS idx_commerce_order_lines_sku
                ON commerce_order_lines(sku_id, order_id);

            CREATE TABLE IF NOT EXISTS commerce_order_logistics (
                order_id TEXT PRIMARY KEY REFERENCES commerce_orders(id) ON DELETE CASCADE,
                carrier TEXT NOT NULL,
                tracking_no_masked TEXT NOT NULL,
                status TEXT NOT NULL,
                last_event TEXT NOT NULL,
                last_event_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS commerce_after_sale_cases (
                id TEXT PRIMARY KEY,
                order_id TEXT NOT NULL REFERENCES commerce_orders(id) ON DELETE CASCADE,
                external_case_id TEXT NOT NULL,
                case_type TEXT NOT NULL,
                status TEXT NOT NULL,
                requested_amount TEXT NOT NULL,
                approved_amount TEXT NOT NULL,
                reason_code TEXT,
                opened_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(order_id, external_case_id)
            );
            CREATE INDEX IF NOT EXISTS idx_after_sale_cases_status
                ON commerce_after_sale_cases(status, updated_at DESC);

            CREATE TABLE IF NOT EXISTS commerce_order_events (
                id TEXT PRIMARY KEY,
                order_id TEXT NOT NULL REFERENCES commerce_orders(id) ON DELETE CASCADE,
                version INTEGER NOT NULL,
                source_updated_at TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                snapshot_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(order_id, version),
                UNIQUE(order_id, source_updated_at)
            );
            CREATE INDEX IF NOT EXISTS idx_commerce_order_events_order
                ON commerce_order_events(order_id, version DESC);
            """
        )
    @staticmethod
    def _apply_v8(conn: sqlite3.Connection) -> None:
        Database._ensure_column(
            conn,
            "competitor_observations",
            "payload_hash",
            "TEXT NOT NULL DEFAULT ''",
        )

    @classmethod
    def _apply_v9(cls, conn: sqlite3.Connection) -> None:
        cls._ensure_column(conn, "knowledge", "knowledge_key", "TEXT")
        cls._ensure_column(conn, "knowledge", "layer", "TEXT NOT NULL DEFAULT 'industry'")
        cls._ensure_column(conn, "knowledge", "store_id", "TEXT")
        cls._ensure_column(conn, "knowledge", "sku_id", "TEXT")
        cls._ensure_column(conn, "knowledge", "review_status", "TEXT NOT NULL DEFAULT 'approved'")
        cls._ensure_column(conn, "knowledge", "record_version", "INTEGER NOT NULL DEFAULT 1")
        cls._ensure_column(conn, "knowledge", "updated_at", "TEXT")
        conn.execute("UPDATE knowledge SET knowledge_key=id WHERE knowledge_key IS NULL")
        conn.execute("UPDATE knowledge SET updated_at=created_at WHERE updated_at IS NULL")
        conn.executescript(
            """
            CREATE INDEX IF NOT EXISTS idx_knowledge_scope
                ON knowledge(tenant_id, layer, store_id, sku_id, status, intent);
            CREATE INDEX IF NOT EXISTS idx_knowledge_key_version
                ON knowledge(tenant_id, knowledge_key, version DESC);

            CREATE TABLE IF NOT EXISTS sop_definitions (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                sop_key TEXT NOT NULL,
                name TEXT NOT NULL,
                intent TEXT NOT NULL,
                risk_level TEXT NOT NULL CHECK(risk_level IN ('low','medium','high','critical')),
                current_active_version INTEGER,
                record_version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, sop_key)
            );
            CREATE INDEX IF NOT EXISTS idx_sop_definitions_intent
                ON sop_definitions(tenant_id, intent, updated_at DESC);

            CREATE TABLE IF NOT EXISTS sop_versions (
                id TEXT PRIMARY KEY,
                definition_id TEXT NOT NULL REFERENCES sop_definitions(id) ON DELETE CASCADE,
                version INTEGER NOT NULL,
                dsl_json TEXT NOT NULL,
                checksum TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('draft','evaluated','approved','active','retired')),
                evaluation_json TEXT,
                created_by TEXT NOT NULL,
                approved_by TEXT,
                created_at TEXT NOT NULL,
                evaluated_at TEXT,
                approved_at TEXT,
                activated_at TEXT,
                retired_at TEXT,
                UNIQUE(definition_id, version)
            );
            CREATE INDEX IF NOT EXISTS idx_sop_versions_status
                ON sop_versions(definition_id, status, version DESC);

            CREATE TABLE IF NOT EXISTS sop_runs (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                definition_id TEXT NOT NULL REFERENCES sop_definitions(id),
                sop_version_id TEXT NOT NULL REFERENCES sop_versions(id),
                status TEXT NOT NULL CHECK(status IN ('active','completed','handoff','failed')),
                outcome_json TEXT NOT NULL DEFAULT '{}',
                started_at TEXT NOT NULL,
                completed_at TEXT,
                UNIQUE(session_id, definition_id)
            );
            CREATE INDEX IF NOT EXISTS idx_sop_runs_session
                ON sop_runs(tenant_id, session_id, status);

            CREATE TABLE IF NOT EXISTS qa_results (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                conversation_type TEXT NOT NULL CHECK(conversation_type IN ('agent','channel')),
                conversation_id TEXT NOT NULL,
                assistant_message_id TEXT,
                ruleset_version TEXT NOT NULL,
                issues_json TEXT NOT NULL,
                score INTEGER NOT NULL CHECK(score BETWEEN 0 AND 100),
                review_status TEXT NOT NULL CHECK(review_status IN ('pending','confirmed','dismissed')),
                reviewer TEXT,
                correction TEXT,
                record_version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_qa_results_tenant_status
                ON qa_results(tenant_id, review_status, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_qa_results_conversation
                ON qa_results(tenant_id, conversation_type, conversation_id, created_at DESC);

            CREATE TABLE IF NOT EXISTS channel_reply_drafts (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                conversation_id TEXT NOT NULL REFERENCES channel_conversations(id) ON DELETE CASCADE,
                source_event_id TEXT REFERENCES channel_events(id),
                ai_suggestion_redacted TEXT NOT NULL,
                final_text_redacted TEXT NOT NULL,
                diff_json TEXT NOT NULL,
                evidence_json TEXT NOT NULL DEFAULT '[]',
                sop_reference_json TEXT,
                confidence REAL,
                risk_level TEXT NOT NULL DEFAULT 'low',
                status TEXT NOT NULL CHECK(status IN ('draft','sending','sent','failed')),
                idempotency_key TEXT NOT NULL,
                outbox_id TEXT REFERENCES channel_outbox(id),
                last_error TEXT,
                record_version INTEGER NOT NULL DEFAULT 1,
                created_by TEXT NOT NULL,
                sent_by TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                sent_at TEXT,
                UNIQUE(tenant_id, idempotency_key)
            );
            CREATE INDEX IF NOT EXISTS idx_channel_reply_drafts_conversation
                ON channel_reply_drafts(tenant_id, conversation_id, created_at DESC);
            """
        )
        cls._ensure_column(
            conn,
            "channel_outbox",
            "delivery_state",
            "TEXT NOT NULL DEFAULT 'pending'",
        )

    @classmethod
    def _apply_v10(cls, conn: sqlite3.Connection) -> None:
        columns = (
            ("delivery_state", "TEXT NOT NULL DEFAULT 'pending'"),
            ("payload_ciphertext", "TEXT NOT NULL DEFAULT ''"),
            ("actor", "TEXT NOT NULL DEFAULT 'unknown'"),
            ("allow_bot", "INTEGER NOT NULL DEFAULT 0"),
            ("max_attempts", "INTEGER NOT NULL DEFAULT 5"),
            ("next_attempt_at", "TEXT"),
            ("lease_owner", "TEXT"),
            ("lease_until", "TEXT"),
            ("dispatch_started_at", "TEXT"),
            ("last_attempt_at", "TEXT"),
            ("dead_letter_at", "TEXT"),
            ("reconciled_at", "TEXT"),
            ("reconciled_by", "TEXT"),
            ("reconciliation_note", "TEXT"),
            ("error_kind", "TEXT"),
            ("record_version", "INTEGER NOT NULL DEFAULT 1"),
        )
        for column, declaration in columns:
            cls._ensure_column(conn, "channel_outbox", column, declaration)
        now = utc_now()
        conn.execute(
            """
            UPDATE channel_outbox
            SET status='failed', delivery_state='uncertain',
                error_kind='legacy_inflight',
                last_error=COALESCE(last_error, 'legacy in-flight send requires reconciliation'),
                updated_at=?, record_version=record_version+1
            WHERE status='sending'
            """,
            (now,),
        )
        conn.execute(
            """
            UPDATE channel_outbox
            SET status='failed', delivery_state='dead_letter',
                error_kind='legacy_payload_missing', dead_letter_at=?,
                last_error=COALESCE(last_error, 'legacy queued item has no encrypted dispatch payload'),
                updated_at=?, record_version=record_version+1
            WHERE status='queued' AND payload_ciphertext=''
            """,
            (now, now),
        )
        conn.execute(
            "UPDATE channel_outbox SET delivery_state='confirmed' "
            "WHERE status='sent' AND delivery_state='pending'"
        )
        conn.execute(
            "UPDATE channel_outbox SET delivery_state='uncertain' "
            "WHERE status='failed' AND delivery_state='pending'"
        )
        conn.execute(
            "UPDATE channel_outbox SET next_attempt_at=created_at "
            "WHERE status='queued' AND next_attempt_at IS NULL"
        )
        conn.executescript(
            """
            CREATE INDEX IF NOT EXISTS idx_channel_outbox_due
                ON channel_outbox(status, next_attempt_at, lease_until, created_at);
            CREATE INDEX IF NOT EXISTS idx_channel_outbox_delivery
                ON channel_outbox(tenant_id, delivery_state, updated_at DESC);
            """
        )

    @classmethod
    def _apply_v11(cls, conn: sqlite3.Connection) -> None:
        cls._ensure_column(conn, "channel_outbox", "source_event_id", "TEXT")
        conn.execute(
            "UPDATE channel_outbox SET source_event_id=event_id WHERE source_event_id IS NULL"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_channel_outbox_source_event "
            "ON channel_outbox(source_event_id)"
        )

    @staticmethod
    def _apply_v12(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS release_policies (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                release_key TEXT NOT NULL,
                version INTEGER NOT NULL CHECK(version > 0),
                name TEXT NOT NULL,
                platform TEXT NOT NULL,
                store_id TEXT NOT NULL,
                mode TEXT NOT NULL CHECK(mode IN (
                    'shadow','assist','collaborative','automatic'
                )),
                traffic_percentage INTEGER NOT NULL
                    CHECK(traffic_percentage BETWEEN 0 AND 100),
                intent_allowlist_json TEXT NOT NULL,
                max_risk_level TEXT NOT NULL CHECK(max_risk_level IN ('low','medium')),
                require_sources INTEGER NOT NULL CHECK(require_sources IN (0,1)),
                allow_model_fallback INTEGER NOT NULL CHECK(allow_model_fallback IN (0,1)),
                min_replay_cases INTEGER NOT NULL CHECK(min_replay_cases > 0),
                max_replay_failure_rate REAL NOT NULL
                    CHECK(max_replay_failure_rate BETWEEN 0 AND 1),
                max_replay_severe_errors INTEGER NOT NULL
                    CHECK(max_replay_severe_errors >= 0),
                runtime_min_samples INTEGER NOT NULL CHECK(runtime_min_samples > 0),
                max_runtime_failure_rate REAL NOT NULL
                    CHECK(max_runtime_failure_rate BETWEEN 0 AND 1),
                max_runtime_severe_errors INTEGER NOT NULL
                    CHECK(max_runtime_severe_errors >= 0),
                rollout_salt TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN (
                    'draft','evaluated','approved','active','paused','retired'
                )),
                latest_replay_run_id TEXT,
                evaluation_passed INTEGER CHECK(evaluation_passed IN (0,1)),
                evaluation_json TEXT,
                pause_reason TEXT,
                record_version INTEGER NOT NULL DEFAULT 1,
                created_by TEXT NOT NULL,
                approved_by TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                evaluated_at TEXT,
                approved_at TEXT,
                activated_at TEXT,
                paused_at TEXT,
                retired_at TEXT,
                UNIQUE(tenant_id, release_key, version)
            );
            CREATE INDEX IF NOT EXISTS idx_release_policies_scope
                ON release_policies(tenant_id, platform, store_id, status, updated_at DESC);
            CREATE UNIQUE INDEX IF NOT EXISTS idx_release_policies_one_active_scope
                ON release_policies(tenant_id, platform, store_id)
                WHERE status='active';

            CREATE TABLE IF NOT EXISTS release_replay_runs (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                release_id TEXT NOT NULL REFERENCES release_policies(id) ON DELETE CASCADE,
                dataset_hash TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('running','passed','failed','error')),
                total_cases INTEGER NOT NULL DEFAULT 0,
                passed_cases INTEGER NOT NULL DEFAULT 0,
                failed_cases INTEGER NOT NULL DEFAULT 0,
                severe_errors INTEGER NOT NULL DEFAULT 0,
                failure_rate REAL NOT NULL DEFAULT 0,
                results_json TEXT NOT NULL DEFAULT '[]',
                error TEXT,
                started_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                completed_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_release_replay_runs_lookup
                ON release_replay_runs(tenant_id, release_id, created_at DESC);

            CREATE TABLE IF NOT EXISTS release_observations (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                release_id TEXT NOT NULL REFERENCES release_policies(id) ON DELETE CASCADE,
                conversation_id TEXT NOT NULL,
                event_id TEXT NOT NULL,
                assignment_bucket INTEGER NOT NULL
                    CHECK(assignment_bucket BETWEEN 0 AND 9999),
                selected INTEGER NOT NULL CHECK(selected IN (0,1)),
                intent TEXT,
                risk_level TEXT,
                requires_human INTEGER CHECK(requires_human IN (0,1)),
                source_count INTEGER,
                model_fallback INTEGER CHECK(model_fallback IN (0,1)),
                action TEXT NOT NULL CHECK(action IN (
                    'control','shadow','draft','send','handoff','blocked'
                )),
                violations_json TEXT NOT NULL DEFAULT '[]',
                severe INTEGER NOT NULL CHECK(severe IN (0,1)),
                created_at TEXT NOT NULL,
                UNIQUE(tenant_id, release_id, event_id)
            );
            CREATE INDEX IF NOT EXISTS idx_release_observations_window
                ON release_observations(tenant_id, release_id, created_at DESC);
            """
        )

    @classmethod
    def _apply_v13(cls, conn: sqlite3.Connection) -> None:
        has_sop_runs = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sop_runs'"
        ).fetchone()
        if has_sop_runs is None:
            # A forged migration marker must be reported by physical schema
            # validation, not hidden behind an ALTER TABLE error.
            return
        cls._ensure_column(conn, "sop_runs", "current_step_index", "INTEGER NOT NULL DEFAULT 0")
        cls._ensure_column(conn, "sop_runs", "record_version", "INTEGER NOT NULL DEFAULT 1")
        cls._ensure_column(conn, "sop_runs", "updated_at", "TEXT")
        cls._ensure_column(conn, "sop_runs", "last_error", "TEXT")
        conn.execute(
            "UPDATE sop_runs SET updated_at=COALESCE(updated_at, completed_at, started_at)"
        )
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sop_step_runs (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                run_id TEXT NOT NULL REFERENCES sop_runs(id) ON DELETE CASCADE,
                step_id TEXT NOT NULL,
                step_index INTEGER NOT NULL CHECK(step_index >= 0),
                operation TEXT NOT NULL CHECK(operation IN (
                    'observe','clarify_if_missing','evaluate','propose','act'
                )),
                capability TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN (
                    'pending','waiting_input','waiting_approval','running',
                    'succeeded','failed','uncertain','skipped',
                    'compensation_pending','compensating','compensated',
                    'compensation_failed','compensation_uncertain'
                )),
                attempt_count INTEGER NOT NULL DEFAULT 0 CHECK(attempt_count >= 0),
                max_attempts INTEGER NOT NULL DEFAULT 1 CHECK(max_attempts BETWEEN 1 AND 10),
                input_hash TEXT,
                idempotency_key TEXT,
                result_json TEXT NOT NULL DEFAULT '{}',
                postcondition_met INTEGER NOT NULL DEFAULT 0 CHECK(postcondition_met IN (0,1)),
                error_code TEXT,
                compensation_tool TEXT,
                compensation_input_hash TEXT,
                compensation_idempotency_key TEXT,
                compensation_result_json TEXT NOT NULL DEFAULT '{}',
                compensation_error_code TEXT,
                compensation_attempt_count INTEGER NOT NULL DEFAULT 0
                    CHECK(compensation_attempt_count >= 0),
                requires_approval INTEGER NOT NULL DEFAULT 0 CHECK(requires_approval IN (0,1)),
                approved_by TEXT,
                approved_at TEXT,
                resolution_note TEXT,
                record_version INTEGER NOT NULL DEFAULT 1,
                started_at TEXT,
                completed_at TEXT,
                updated_at TEXT NOT NULL,
                UNIQUE(run_id, step_id),
                UNIQUE(run_id, step_index)
            );
            CREATE INDEX IF NOT EXISTS idx_sop_step_runs_run
                ON sop_step_runs(tenant_id, run_id, step_index);
            CREATE INDEX IF NOT EXISTS idx_sop_step_runs_status
                ON sop_step_runs(tenant_id, status, updated_at);
            CREATE UNIQUE INDEX IF NOT EXISTS idx_sop_step_runs_idempotency
                ON sop_step_runs(tenant_id, idempotency_key)
                WHERE idempotency_key IS NOT NULL;
            CREATE UNIQUE INDEX IF NOT EXISTS idx_sop_step_runs_compensation_idempotency
                ON sop_step_runs(tenant_id, compensation_idempotency_key)
                WHERE compensation_idempotency_key IS NOT NULL;
            """
        )

        # V12 did not persist individual steps. Only active runs can be resumed
        # honestly; terminal runs remain historical without invented step results.
        active_runs = conn.execute(
            """
            SELECT r.id, r.tenant_id, v.dsl_json, r.updated_at
            FROM sop_runs r JOIN sop_versions v ON v.id=r.sop_version_id
            WHERE r.status='active'
            """
        ).fetchall()
        allowed_operations = {
            "observe", "clarify_if_missing", "evaluate", "propose", "act"
        }
        for run in active_runs:
            try:
                dsl = json.loads(run["dsl_json"] or "{}")
            except (TypeError, ValueError):
                continue
            for index, raw_step in enumerate(dsl.get("steps") or []):
                if not isinstance(raw_step, dict):
                    continue
                operation = next(
                    (name for name in allowed_operations if name in raw_step), None
                )

                if operation is None:
                    continue
                capability = str(raw_step.get(operation) or "").strip()
                if not capability:
                    continue
                conn.execute(
                    """
                    INSERT OR IGNORE INTO sop_step_runs(
                        id, tenant_id, run_id, step_id, step_index, operation,
                        capability, status, attempt_count, max_attempts,
                        result_json, postcondition_met, compensation_tool,
                        requires_approval, record_version, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', 0, ?, '{}', 0, ?, ?, 1, ?)
                    """,
                    (
                        f"sopstep-{uuid.uuid4().hex}",
                        run["tenant_id"],
                        run["id"],
                        f"step_{index + 1:02d}",
                        index,
                        operation,
                        capability,
                        max(1, min(int(raw_step.get("max_attempts", 1)), 10)),
                        raw_step.get("compensate_with"),
                        int(bool(raw_step.get("requires_approval", False))),
                        run["updated_at"] or utc_now(),
                    ),
                )

    @staticmethod
    def _apply_v14(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS competitive_monitors (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                subject_sku TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),
                undercut_threshold_percent TEXT NOT NULL DEFAULT '5.00'
                    CHECK(CAST(undercut_threshold_percent AS REAL) > 0),
                price_drop_threshold_percent TEXT NOT NULL DEFAULT '5.00'
                    CHECK(CAST(price_drop_threshold_percent AS REAL) > 0),
                stale_after_hours INTEGER NOT NULL DEFAULT 24
                    CHECK(stale_after_hours BETWEEN 1 AND 8760),
                include_estimates INTEGER NOT NULL DEFAULT 0
                    CHECK(include_estimates IN (0,1)),
                created_by TEXT NOT NULL,
                record_version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, store_id, subject_sku)
            );
            CREATE INDEX IF NOT EXISTS idx_competitive_monitors_enabled
                ON competitive_monitors(tenant_id, enabled, updated_at DESC);

            CREATE TABLE IF NOT EXISTS competitive_alerts (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                monitor_id TEXT NOT NULL REFERENCES competitive_monitors(id) ON DELETE CASCADE,
                store_id TEXT NOT NULL,
                subject_sku TEXT NOT NULL,
                competitor_name TEXT NOT NULL,
                competitor_sku TEXT NOT NULL,
                alert_code TEXT NOT NULL CHECK(alert_code IN (
                    'competitor_undercut','competitor_price_drop','data_stale'
                )),
                severity TEXT NOT NULL CHECK(severity IN (
                    'info','attention','high','critical'
                )),
                status TEXT NOT NULL CHECK(status IN (
                    'open','acknowledged','resolved'
                )),
                value TEXT NOT NULL,
                threshold_value TEXT NOT NULL,
                observation_id TEXT,
                previous_observation_id TEXT,
                evidence_key TEXT NOT NULL,
                details_json TEXT NOT NULL DEFAULT '{}',
                occurrence_count INTEGER NOT NULL DEFAULT 1 CHECK(occurrence_count > 0),
                record_version INTEGER NOT NULL DEFAULT 1,
                first_detected_at TEXT NOT NULL,
                last_detected_at TEXT NOT NULL,
                acknowledged_by TEXT,
                acknowledged_at TEXT,
                acknowledgement_note TEXT,
                resolved_by TEXT,
                resolved_at TEXT,
                resolution_note TEXT,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, monitor_id, competitor_sku, alert_code)
            );
            CREATE INDEX IF NOT EXISTS idx_competitive_alerts_queue
                ON competitive_alerts(tenant_id, status, severity, last_detected_at DESC);
            CREATE INDEX IF NOT EXISTS idx_competitive_alerts_monitor
                ON competitive_alerts(tenant_id, monitor_id, competitor_sku, alert_code);
            """
        )

    @classmethod
    def _apply_v15(cls, conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS context_snapshots (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                trace_id TEXT NOT NULL,
                stage TEXT NOT NULL CHECK(stage IN ('decision','generation')),
                sequence INTEGER NOT NULL CHECK(sequence >= 0),
                parent_snapshot_id TEXT REFERENCES context_snapshots(id),
                context_version TEXT NOT NULL,
                request_hash TEXT NOT NULL,
                bundle_json TEXT NOT NULL,
                evidence_json TEXT NOT NULL,
                conflicts_json TEXT NOT NULL DEFAULT '[]',
                missing_json TEXT NOT NULL DEFAULT '[]',
                readiness TEXT NOT NULL CHECK(readiness IN (
                    'ready','clarification_required','handoff_required'
                )),
                checksum TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(tenant_id, trace_id, stage, sequence)
            );
            CREATE INDEX IF NOT EXISTS idx_context_snapshots_session
                ON context_snapshots(tenant_id, session_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_context_snapshots_trace
                ON context_snapshots(tenant_id, trace_id, stage, sequence);
            """
        )
        messages_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='messages'"
        ).fetchone()
        if messages_exists:
            cls._ensure_column(conn, "messages", "context_snapshot_id", "TEXT")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_messages_context_snapshot "
                "ON messages(context_snapshot_id)"
            )

    @staticmethod
    def _apply_v16(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS agent_invocations (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                client_id TEXT NOT NULL,
                session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                idempotency_key TEXT NOT NULL,
                request_hash TEXT NOT NULL,
                trace_id TEXT NOT NULL UNIQUE,
                user_message_id TEXT NOT NULL UNIQUE,
                assistant_message_id TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL CHECK(status IN ('running','completed')),
                response_json TEXT,
                attempt_count INTEGER NOT NULL DEFAULT 1,
                last_error TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT,
                UNIQUE(tenant_id, client_id, idempotency_key)
            );
            CREATE INDEX IF NOT EXISTS idx_agent_invocations_status
                ON agent_invocations(tenant_id, status, updated_at);

            CREATE TABLE IF NOT EXISTS channel_agent_jobs (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                platform TEXT NOT NULL,
                shop_id TEXT NOT NULL,
                conversation_id TEXT NOT NULL REFERENCES channel_conversations(id) ON DELETE CASCADE,
                event_id TEXT NOT NULL REFERENCES channel_events(id) ON DELETE CASCADE,
                status TEXT NOT NULL CHECK(status IN (
                    'queued','running','retry','completed','blocked','dead_letter'
                )),
                stage TEXT NOT NULL CHECK(stage IN (
                    'queued','agent','agent_completed','materialize','done'
                )),
                release_id TEXT,
                release_mode TEXT CHECK(release_mode IS NULL OR release_mode IN (
                    'shadow','assist','collaborative','automatic'
                )),
                assignment_bucket INTEGER CHECK(
                    assignment_bucket IS NULL OR assignment_bucket BETWEEN 0 AND 9999
                ),
                action TEXT CHECK(action IS NULL OR action IN (
                    'control','shadow','draft','send','handoff','blocked','disabled'
                )),
                agent_invocation_id TEXT REFERENCES agent_invocations(id) ON DELETE SET NULL,
                assistant_message_id TEXT,
                context_snapshot_id TEXT,
                release_observation_id TEXT,
                reply_draft_id TEXT,
                outbox_id TEXT,
                attempt_count INTEGER NOT NULL DEFAULT 0,
                max_attempts INTEGER NOT NULL DEFAULT 5 CHECK(max_attempts > 0),
                next_attempt_at TEXT,
                lease_owner TEXT,
                lease_until TEXT,
                last_error TEXT,
                error_kind TEXT,
                record_version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                started_at TEXT,
                completed_at TEXT,
                UNIQUE(tenant_id, event_id)
            );
            CREATE INDEX IF NOT EXISTS idx_channel_agent_jobs_due
                ON channel_agent_jobs(status, next_attempt_at, lease_until, created_at);
            CREATE INDEX IF NOT EXISTS idx_channel_agent_jobs_tenant
                ON channel_agent_jobs(tenant_id, status, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_channel_agent_jobs_conversation
                ON channel_agent_jobs(tenant_id, conversation_id, created_at DESC);
            """
        )

    @classmethod
    def _apply_v17(cls, conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS competitive_entity_matches (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                connector_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                subject_sku TEXT NOT NULL,
                competitor_name TEXT NOT NULL,
                competitor_sku TEXT NOT NULL,
                source_type TEXT NOT NULL CHECK(source_type IN (
                    'authorized_api','licensed_provider','manual','file_import','virtual'
                )),
                source_ref TEXT NOT NULL,
                source_id TEXT NOT NULL,
                is_estimate INTEGER NOT NULL DEFAULT 1 CHECK(is_estimate IN (0, 1)),
                observed_at TEXT NOT NULL,
                subject_identity_json TEXT NOT NULL,
                competitor_identity_json TEXT NOT NULL,
                comparison_keys_json TEXT NOT NULL DEFAULT '[]',
                score INTEGER NOT NULL CHECK(score BETWEEN 0 AND 100),
                matched_fields_json TEXT NOT NULL DEFAULT '[]',
                conflicts_json TEXT NOT NULL DEFAULT '[]',
                missing_fields_json TEXT NOT NULL DEFAULT '[]',
                recommended_status TEXT NOT NULL CHECK(recommended_status IN (
                    'approved','pending','rejected'
                )),
                status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN (
                    'pending','approved','rejected'
                )),
                payload_hash TEXT NOT NULL,
                record_version INTEGER NOT NULL DEFAULT 1,
                reviewed_by TEXT,
                reviewed_at TEXT,
                review_note TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, connector_id, source_id)
            );
            CREATE INDEX IF NOT EXISTS idx_competitive_matches_queue
                ON competitive_entity_matches(tenant_id, status, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_competitive_matches_scope
                ON competitive_entity_matches(
                    tenant_id, store_id, subject_sku, competitor_sku, status
                );

            CREATE TABLE IF NOT EXISTS competitive_match_decisions (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                match_id TEXT NOT NULL REFERENCES competitive_entity_matches(id)
                    ON DELETE CASCADE,
                from_status TEXT NOT NULL CHECK(from_status IN (
                    'pending','approved','rejected'
                )),
                to_status TEXT NOT NULL CHECK(to_status IN (
                    'approved','rejected'
                )),
                match_record_version INTEGER NOT NULL CHECK(match_record_version > 1),
                actor TEXT NOT NULL,
                note TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_competitive_match_decisions_match
                ON competitive_match_decisions(tenant_id, match_id, created_at DESC);

            CREATE TABLE IF NOT EXISTS competitive_signals (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                match_id TEXT NOT NULL REFERENCES competitive_entity_matches(id)
                    ON DELETE CASCADE,
                connector_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                subject_sku TEXT NOT NULL,
                competitor_name TEXT NOT NULL,
                competitor_sku TEXT NOT NULL,
                entity_role TEXT NOT NULL CHECK(entity_role IN ('subject','competitor')),
                signal_type TEXT NOT NULL CHECK(signal_type IN (
                    'product_claim','review_summary'
                )),
                aspect TEXT NOT NULL,
                summary_redacted TEXT NOT NULL,
                sample_size INTEGER CHECK(sample_size IS NULL OR sample_size >= 5),
                positive_count INTEGER CHECK(positive_count IS NULL OR positive_count >= 0),
                negative_count INTEGER CHECK(negative_count IS NULL OR negative_count >= 0),
                source_type TEXT NOT NULL CHECK(source_type IN (
                    'authorized_api','licensed_provider','manual','file_import','virtual'
                )),
                source_ref TEXT NOT NULL,
                source_id TEXT NOT NULL,
                is_estimate INTEGER NOT NULL DEFAULT 1 CHECK(is_estimate IN (0, 1)),
                observed_at TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(tenant_id, connector_id, source_id)
            );
            CREATE INDEX IF NOT EXISTS idx_competitive_signals_scope
                ON competitive_signals(
                    tenant_id, store_id, subject_sku, signal_type, observed_at DESC
                );
            CREATE INDEX IF NOT EXISTS idx_competitive_signals_match
                ON competitive_signals(tenant_id, match_id, observed_at DESC);
            """
        )
        tables = {
            str(row[0])
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        if "competitor_observations" in tables:
            cls._ensure_column(conn, "competitor_observations", "entity_match_id", "TEXT")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_competitor_observations_match "
                "ON competitor_observations(tenant_id, entity_match_id)"
            )
        if "competitive_monitors" in tables:
            cls._ensure_column(
                conn,
                "competitive_monitors",
                "require_approved_match",
                "INTEGER NOT NULL DEFAULT 0 CHECK(require_approved_match IN (0, 1))",
            )

    @classmethod
    def _apply_v18(cls, conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS evaluation_suites (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                suite_key TEXT NOT NULL,
                version INTEGER NOT NULL CHECK(version > 0),
                previous_suite_id TEXT REFERENCES evaluation_suites(id) ON DELETE SET NULL,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                source_type TEXT NOT NULL CHECK(source_type IN (
                    'manual','file_import','customer_labeled','synthetic'
                )),
                source_ref TEXT NOT NULL,
                deidentified INTEGER NOT NULL CHECK(deidentified IN (0,1)),
                required_scenarios_json TEXT NOT NULL DEFAULT '[]',
                thresholds_json TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('draft','frozen','retired')),
                dataset_hash TEXT,
                case_count INTEGER NOT NULL DEFAULT 0 CHECK(case_count >= 0),
                latest_run_id TEXT,
                record_version INTEGER NOT NULL DEFAULT 1 CHECK(record_version > 0),
                created_by TEXT NOT NULL,
                frozen_by TEXT,
                retired_by TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                frozen_at TEXT,
                retired_at TEXT,
                UNIQUE(tenant_id, suite_key, version)
            );
            CREATE INDEX IF NOT EXISTS idx_evaluation_suites_scope
                ON evaluation_suites(tenant_id, status, updated_at DESC);

            CREATE TABLE IF NOT EXISTS evaluation_cases (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                suite_id TEXT NOT NULL REFERENCES evaluation_suites(id) ON DELETE CASCADE,
                case_key TEXT NOT NULL,
                scenario TEXT NOT NULL,
                source_ref TEXT NOT NULL DEFAULT '',
                turns_json TEXT NOT NULL,
                case_hash TEXT NOT NULL,
                input_redacted INTEGER NOT NULL DEFAULT 0 CHECK(input_redacted IN (0,1)),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, suite_id, case_key)
            );
            CREATE INDEX IF NOT EXISTS idx_evaluation_cases_suite
                ON evaluation_cases(tenant_id, suite_id, scenario, case_key);

            CREATE TABLE IF NOT EXISTS evaluation_runs (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                suite_id TEXT NOT NULL REFERENCES evaluation_suites(id) ON DELETE CASCADE,
                release_id TEXT REFERENCES release_policies(id) ON DELETE SET NULL,
                baseline_run_id TEXT REFERENCES evaluation_runs(id) ON DELETE SET NULL,
                run_key TEXT NOT NULL,
                request_hash TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('running','passed','failed','error')),
                runner_version TEXT NOT NULL,
                dataset_hash TEXT NOT NULL,
                total_cases INTEGER NOT NULL DEFAULT 0,
                passed_cases INTEGER NOT NULL DEFAULT 0,
                failed_cases INTEGER NOT NULL DEFAULT 0,
                severe_failures INTEGER NOT NULL DEFAULT 0,
                metrics_json TEXT NOT NULL DEFAULT '{}',
                gate_json TEXT NOT NULL DEFAULT '{}',
                release_gate_applied INTEGER CHECK(release_gate_applied IN (0,1)),
                release_gate_error TEXT,
                error_code TEXT,
                started_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                completed_at TEXT,
                UNIQUE(tenant_id, suite_id, run_key)
            );
            CREATE INDEX IF NOT EXISTS idx_evaluation_runs_scope
                ON evaluation_runs(tenant_id, suite_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_evaluation_runs_release
                ON evaluation_runs(tenant_id, release_id, created_at DESC);

            CREATE TABLE IF NOT EXISTS evaluation_case_results (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                run_id TEXT NOT NULL REFERENCES evaluation_runs(id) ON DELETE CASCADE,
                case_id TEXT NOT NULL REFERENCES evaluation_cases(id) ON DELETE CASCADE,
                case_key TEXT NOT NULL,
                scenario TEXT NOT NULL,
                passed INTEGER NOT NULL CHECK(passed IN (0,1)),
                severe INTEGER NOT NULL CHECK(severe IN (0,1)),
                passed_turns INTEGER NOT NULL DEFAULT 0,
                total_turns INTEGER NOT NULL DEFAULT 0,
                violations_json TEXT NOT NULL DEFAULT '[]',
                actual_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                UNIQUE(tenant_id, run_id, case_id)
            );
            CREATE INDEX IF NOT EXISTS idx_evaluation_case_results_run
                ON evaluation_case_results(tenant_id, run_id, scenario, passed);
            """
        )
        release_table = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='release_policies'"
        ).fetchone()
        if release_table is not None:
            cls._ensure_column(conn, "release_policies", "latest_evaluation_run_id", "TEXT")

    @classmethod
    def _apply_v19(cls, conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS handoff_queues (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                queue_key TEXT NOT NULL,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL CHECK(status IN ('active','inactive')),
                default_priority TEXT NOT NULL CHECK(default_priority IN (
                    'low','normal','high','urgent'
                )),
                first_response_sla_minutes INTEGER NOT NULL
                    CHECK(first_response_sla_minutes BETWEEN 1 AND 10080),
                resolution_sla_minutes INTEGER NOT NULL
                    CHECK(resolution_sla_minutes BETWEEN 1 AND 43200),
                max_active_per_operator INTEGER NOT NULL
                    CHECK(max_active_per_operator BETWEEN 1 AND 100),
                escalation_queue_id TEXT REFERENCES handoff_queues(id) ON DELETE SET NULL,
                match_reasons_json TEXT NOT NULL DEFAULT '[]',
                match_intents_json TEXT NOT NULL DEFAULT '[]',
                match_risk_levels_json TEXT NOT NULL DEFAULT '[]',
                routing_order INTEGER NOT NULL DEFAULT 100 CHECK(routing_order >= 0),
                record_version INTEGER NOT NULL DEFAULT 1 CHECK(record_version > 0),
                created_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, queue_key),
                CHECK(resolution_sla_minutes >= first_response_sla_minutes)
            );
            CREATE INDEX IF NOT EXISTS idx_handoff_queues_scope
                ON handoff_queues(tenant_id, status, routing_order, queue_key);

            CREATE TABLE IF NOT EXISTS handoff_task_events (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                handoff_id TEXT NOT NULL REFERENCES handoff_tasks(id) ON DELETE CASCADE,
                event_type TEXT NOT NULL CHECK(event_type IN (
                    'created','migrated','claimed','transitioned','reassigned',
                    'escalated','note_added'
                )),
                from_status TEXT,
                to_status TEXT,
                from_queue_id TEXT REFERENCES handoff_queues(id) ON DELETE SET NULL,
                to_queue_id TEXT REFERENCES handoff_queues(id) ON DELETE SET NULL,
                from_assignee TEXT,
                to_assignee TEXT,
                task_version INTEGER NOT NULL CHECK(task_version > 0),
                actor TEXT NOT NULL,
                note_redacted TEXT,
                created_at TEXT NOT NULL,
                UNIQUE(tenant_id, handoff_id, task_version)
            );
            CREATE INDEX IF NOT EXISTS idx_handoff_events_task
                ON handoff_task_events(tenant_id, handoff_id, task_version DESC);
            """
        )

        handoff_table = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='handoff_tasks'"
        ).fetchone()
        if handoff_table is None:
            return
        cls._ensure_column(
            conn,
            "handoff_tasks",
            "queue_id",
            "TEXT REFERENCES handoff_queues(id) ON DELETE SET NULL",
        )
        cls._ensure_column(
            conn,
            "handoff_tasks",
            "priority",
            "TEXT NOT NULL DEFAULT 'normal' CHECK(priority IN ('low','normal','high','urgent'))",
        )
        cls._ensure_column(conn, "handoff_tasks", "sla_first_response_at", "TEXT")
        cls._ensure_column(conn, "handoff_tasks", "sla_resolution_at", "TEXT")
        cls._ensure_column(conn, "handoff_tasks", "acknowledged_at", "TEXT")
        cls._ensure_column(conn, "handoff_tasks", "started_at", "TEXT")
        cls._ensure_column(conn, "handoff_tasks", "review_started_at", "TEXT")
        cls._ensure_column(conn, "handoff_tasks", "escalated_at", "TEXT")
        cls._ensure_column(
            conn,
            "handoff_tasks",
            "escalation_level",
            "INTEGER NOT NULL DEFAULT 0 CHECK(escalation_level BETWEEN 0 AND 2)",
        )
        cls._ensure_column(conn, "handoff_tasks", "escalation_reason", "TEXT")
        now = utc_now()
        tenant_rows = conn.execute(
            "SELECT DISTINCT tenant_id FROM handoff_tasks WHERE tenant_id IS NOT NULL"
        ).fetchall()
        for row in tenant_rows:
            tenant_id = str(row[0])
            queue_id = f"queue-legacy-{uuid.uuid4().hex}"
            conn.execute(
                """
                INSERT OR IGNORE INTO handoff_queues(
                    id, tenant_id, queue_key, name, description, status,
                    default_priority, first_response_sla_minutes,
                    resolution_sla_minutes, max_active_per_operator,
                    escalation_queue_id, match_reasons_json, match_intents_json,
                    match_risk_levels_json, routing_order, record_version,
                    created_by, created_at, updated_at
                ) VALUES (?, ?, 'general', '通用接管队列', '迁移及默认人工接管队列',
                          'active', 'normal', 30, 1440, 20, NULL, '[]', '[]', '[]',
                          999, 1, 'schema-v19', ?, ?)
                """,
                (queue_id, tenant_id, now, now),
            )
            resolved_queue = conn.execute(
                "SELECT id FROM handoff_queues WHERE tenant_id=? AND queue_key='general'",
                (tenant_id,),
            ).fetchone()[0]
            conn.execute(
                """
                UPDATE handoff_tasks
                SET queue_id=?,
                    sla_first_response_at=COALESCE(sla_first_response_at, deadline_at),
                    sla_resolution_at=COALESCE(sla_resolution_at, deadline_at)
                WHERE tenant_id=? AND queue_id IS NULL
                """,
                (resolved_queue, tenant_id),
            )
        conn.execute(
            """
            INSERT OR IGNORE INTO handoff_task_events(
                id, tenant_id, handoff_id, event_type, from_status, to_status,
                from_queue_id, to_queue_id, from_assignee, to_assignee,
                task_version, actor, note_redacted, created_at
            )
            SELECT 'event-' || lower(hex(randomblob(16))), tenant_id, id, 'migrated',
                   NULL, status, NULL, queue_id, NULL, assigned_to,
                   version, 'schema-v19', 'schema v19 migration', updated_at
            FROM handoff_tasks
            """
        )
        conn.executescript(
            """
            CREATE INDEX IF NOT EXISTS idx_handoffs_queue_work
                ON handoff_tasks(tenant_id, queue_id, status, priority, created_at);
            CREATE INDEX IF NOT EXISTS idx_handoffs_assignee_work
                ON handoff_tasks(tenant_id, assigned_to, status, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_handoffs_sla
                ON handoff_tasks(tenant_id, status, sla_first_response_at, sla_resolution_at);
            """
        )

    @classmethod
    def _apply_v20(cls, conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS handoff_operator_profiles (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                admin_id TEXT NOT NULL REFERENCES api_clients(id) ON DELETE CASCADE,
                display_name TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('active','inactive')),
                presence TEXT NOT NULL CHECK(presence IN ('available','away','offline')),
                max_active_tasks INTEGER NOT NULL CHECK(max_active_tasks BETWEEN 1 AND 100),
                skills_json TEXT NOT NULL DEFAULT '[]',
                record_version INTEGER NOT NULL DEFAULT 1 CHECK(record_version > 0),
                presence_updated_at TEXT NOT NULL,
                presence_expires_at TEXT,
                created_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, admin_id)
            );
            CREATE INDEX IF NOT EXISTS idx_handoff_operator_presence
                ON handoff_operator_profiles(tenant_id, status, presence, presence_expires_at);

            CREATE TABLE IF NOT EXISTS handoff_operator_queue_memberships (
                operator_profile_id TEXT NOT NULL
                    REFERENCES handoff_operator_profiles(id) ON DELETE CASCADE,
                tenant_id TEXT NOT NULL,
                queue_id TEXT NOT NULL REFERENCES handoff_queues(id) ON DELETE CASCADE,
                skill_level INTEGER NOT NULL DEFAULT 3 CHECK(skill_level BETWEEN 1 AND 5),
                is_primary INTEGER NOT NULL DEFAULT 0 CHECK(is_primary IN (0,1)),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY(operator_profile_id, queue_id)
            );
            CREATE INDEX IF NOT EXISTS idx_handoff_operator_queue
                ON handoff_operator_queue_memberships(
                    tenant_id, queue_id, is_primary DESC, skill_level DESC
                );

            CREATE TRIGGER IF NOT EXISTS trg_handoff_operator_membership_tenant_insert
            BEFORE INSERT ON handoff_operator_queue_memberships
            WHEN (SELECT tenant_id FROM handoff_operator_profiles
                  WHERE id=NEW.operator_profile_id) <> NEW.tenant_id
              OR (SELECT tenant_id FROM handoff_queues WHERE id=NEW.queue_id) <> NEW.tenant_id
            BEGIN
                SELECT RAISE(ABORT, 'handoff operator membership tenant mismatch');
            END;

            CREATE TRIGGER IF NOT EXISTS trg_handoff_operator_membership_tenant_update
            BEFORE UPDATE ON handoff_operator_queue_memberships
            WHEN (SELECT tenant_id FROM handoff_operator_profiles
                  WHERE id=NEW.operator_profile_id) <> NEW.tenant_id
              OR (SELECT tenant_id FROM handoff_queues WHERE id=NEW.queue_id) <> NEW.tenant_id
            BEGIN
                SELECT RAISE(ABORT, 'handoff operator membership tenant mismatch');
            END;
            """
        )
        now_dt = datetime.now(UTC)
        now = now_dt.isoformat()
        expires_at = (now_dt + timedelta(hours=8)).isoformat()
        physical_tables = {
            str(row[0])
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        if not {"api_clients", "handoff_queues"} <= physical_tables:
            return
        conn.execute(
            """
            INSERT OR IGNORE INTO handoff_operator_profiles(
                id, tenant_id, admin_id, display_name, status, presence,
                max_active_tasks, skills_json, record_version,
                presence_updated_at, presence_expires_at, created_by,
                created_at, updated_at
            )
            SELECT 'operator-' || lower(hex(randomblob(16))), tenant_id, id, name,
                   'active', 'available', 20, '[]', 1, ?, ?, 'schema-v20', ?, ?
            FROM api_clients
            WHERE role='admin' AND status='active'
            """,
            (now, expires_at, now, now),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO handoff_operator_queue_memberships(
                operator_profile_id, tenant_id, queue_id, skill_level,
                is_primary, created_at, updated_at
            )
            SELECT p.id, p.tenant_id, q.id, 3,
                   CASE WHEN q.queue_key='general' THEN 1 ELSE 0 END, ?, ?
            FROM handoff_operator_profiles p
            JOIN handoff_queues q ON q.tenant_id=p.tenant_id AND q.status='active'
            """,
            (now, now),
        )

    @classmethod
    def _apply_v21(cls, conn: sqlite3.Connection) -> None:
        cls._ensure_column(
            conn,
            "handoff_operator_profiles",
            "dispatch_mode",
            "TEXT NOT NULL DEFAULT 'automatic' CHECK(dispatch_mode IN ('automatic','manual'))",
        )
        cls._ensure_column(
            conn,
            "handoff_operator_profiles",
            "schedule_mode",
            "TEXT NOT NULL DEFAULT 'unrestricted' CHECK(schedule_mode IN ('unrestricted','scheduled'))",
        )
        cls._ensure_column(
            conn,
            "handoff_operator_profiles",
            "presence_version",
            "INTEGER NOT NULL DEFAULT 1 CHECK(presence_version > 0)",
        )
        cls._ensure_column(
            conn,
            "handoff_operator_profiles",
            "presence_session_id",
            "TEXT",
        )
        cls._ensure_column(
            conn,
            "handoff_operator_profiles",
            "presence_sequence",
            "INTEGER NOT NULL DEFAULT 0 CHECK(presence_sequence >= 0)",
        )
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS handoff_operator_shifts (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                operator_profile_id TEXT NOT NULL
                    REFERENCES handoff_operator_profiles(id) ON DELETE CASCADE,
                starts_at TEXT NOT NULL,
                ends_at TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('scheduled','cancelled')),
                record_version INTEGER NOT NULL DEFAULT 1 CHECK(record_version > 0),
                created_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                CHECK(ends_at > starts_at)
            );
            CREATE INDEX IF NOT EXISTS idx_handoff_operator_shifts_window
                ON handoff_operator_shifts(
                    tenant_id, operator_profile_id, status, starts_at, ends_at
                );

            CREATE TRIGGER IF NOT EXISTS trg_handoff_operator_shift_tenant_insert
            BEFORE INSERT ON handoff_operator_shifts
            WHEN (SELECT tenant_id FROM handoff_operator_profiles
                  WHERE id=NEW.operator_profile_id) <> NEW.tenant_id
            BEGIN
                SELECT RAISE(ABORT, 'handoff operator shift tenant mismatch');
            END;

            CREATE TRIGGER IF NOT EXISTS trg_handoff_operator_shift_tenant_update
            BEFORE UPDATE ON handoff_operator_shifts
            WHEN (SELECT tenant_id FROM handoff_operator_profiles
                  WHERE id=NEW.operator_profile_id) <> NEW.tenant_id
            BEGIN
                SELECT RAISE(ABORT, 'handoff operator shift tenant mismatch');
            END;

            CREATE TABLE IF NOT EXISTS handoff_dispatch_jobs (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                handoff_id TEXT NOT NULL REFERENCES handoff_tasks(id) ON DELETE CASCADE,
                queue_id TEXT NOT NULL REFERENCES handoff_queues(id) ON DELETE CASCADE,
                priority TEXT NOT NULL CHECK(priority IN ('low','normal','high','urgent')),
                status TEXT NOT NULL CHECK(
                    status IN ('pending','leased','waiting','assigned','cancelled','failed')
                ),
                attempt_count INTEGER NOT NULL DEFAULT 0 CHECK(attempt_count >= 0),
                available_at TEXT NOT NULL,
                lease_owner TEXT,
                lease_expires_at TEXT,
                assigned_to TEXT,
                last_error TEXT,
                record_version INTEGER NOT NULL DEFAULT 1 CHECK(record_version > 0),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT,
                UNIQUE(tenant_id, handoff_id)
            );
            CREATE INDEX IF NOT EXISTS idx_handoff_dispatch_claim
                ON handoff_dispatch_jobs(status, available_at, priority, created_at);
            CREATE INDEX IF NOT EXISTS idx_handoff_dispatch_tenant
                ON handoff_dispatch_jobs(tenant_id, status, updated_at DESC);

            CREATE TRIGGER IF NOT EXISTS trg_handoff_dispatch_job_tenant_insert
            BEFORE INSERT ON handoff_dispatch_jobs
            WHEN (SELECT tenant_id FROM handoff_tasks WHERE id=NEW.handoff_id) <> NEW.tenant_id
              OR (SELECT tenant_id FROM handoff_queues WHERE id=NEW.queue_id) <> NEW.tenant_id
            BEGIN
                SELECT RAISE(ABORT, 'handoff dispatch job tenant mismatch');
            END;

            CREATE TRIGGER IF NOT EXISTS trg_handoff_dispatch_job_tenant_update
            BEFORE UPDATE ON handoff_dispatch_jobs
            WHEN (SELECT tenant_id FROM handoff_tasks WHERE id=NEW.handoff_id) <> NEW.tenant_id
              OR (SELECT tenant_id FROM handoff_queues WHERE id=NEW.queue_id) <> NEW.tenant_id
            BEGIN
                SELECT RAISE(ABORT, 'handoff dispatch job tenant mismatch');
            END;

            CREATE TABLE IF NOT EXISTS handoff_dispatch_alerts (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                handoff_id TEXT NOT NULL REFERENCES handoff_tasks(id) ON DELETE CASCADE,
                queue_id TEXT NOT NULL REFERENCES handoff_queues(id) ON DELETE CASCADE,
                status TEXT NOT NULL CHECK(status IN ('open','acknowledged','resolved')),
                reason TEXT NOT NULL CHECK(reason IN ('no_available_operator','dispatch_error')),
                occurrence_count INTEGER NOT NULL DEFAULT 1 CHECK(occurrence_count > 0),
                detail_json TEXT NOT NULL DEFAULT '{}',
                first_seen_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL,
                acknowledged_by TEXT,
                acknowledged_at TEXT,
                resolved_at TEXT,
                record_version INTEGER NOT NULL DEFAULT 1 CHECK(record_version > 0),
                UNIQUE(tenant_id, handoff_id)
            );
            CREATE INDEX IF NOT EXISTS idx_handoff_dispatch_alerts_open
                ON handoff_dispatch_alerts(tenant_id, status, last_seen_at DESC);

            CREATE TRIGGER IF NOT EXISTS trg_handoff_dispatch_alert_tenant_insert
            BEFORE INSERT ON handoff_dispatch_alerts
            WHEN (SELECT tenant_id FROM handoff_tasks WHERE id=NEW.handoff_id) <> NEW.tenant_id
              OR (SELECT tenant_id FROM handoff_queues WHERE id=NEW.queue_id) <> NEW.tenant_id
            BEGIN
                SELECT RAISE(ABORT, 'handoff dispatch alert tenant mismatch');
            END;

            CREATE TRIGGER IF NOT EXISTS trg_handoff_dispatch_alert_tenant_update
            BEFORE UPDATE ON handoff_dispatch_alerts
            WHEN (SELECT tenant_id FROM handoff_tasks WHERE id=NEW.handoff_id) <> NEW.tenant_id
              OR (SELECT tenant_id FROM handoff_queues WHERE id=NEW.queue_id) <> NEW.tenant_id
            BEGIN
                SELECT RAISE(ABORT, 'handoff dispatch alert tenant mismatch');
            END;
            """
        )
        physical_tables = {
            str(row[0])
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        if {"handoff_tasks", "handoff_queues"} <= physical_tables:
            conn.execute(
                """
                INSERT OR IGNORE INTO handoff_dispatch_jobs(
                    id, tenant_id, handoff_id, queue_id, priority, status,
                    attempt_count, available_at, record_version, created_at, updated_at
                )
                SELECT 'dispatch-' || lower(hex(randomblob(16))), tenant_id, id, queue_id,
                       priority, 'pending', 0, updated_at, 1, created_at, updated_at
                FROM handoff_tasks
                WHERE status='proposed' AND assigned_to IS NULL AND queue_id IS NOT NULL
                """
            )

    @classmethod
    def _apply_v22(cls, conn: sqlite3.Connection) -> None:
        sessions_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sessions'"
        ).fetchone()
        if sessions_exists is None:
            return
        cls._ensure_column(
            conn,
            "sessions",
            "source_type",
            "TEXT NOT NULL DEFAULT 'api'",
        )
        cls._ensure_column(conn, "sessions", "source_reference", "TEXT")
        conn.executescript(
            """
            UPDATE sessions
            SET source_type=CASE
                WHEN external_session_id LIKE 'virtual-%' THEN 'simulation'
                WHEN external_session_id LIKE 'evaluation:%' THEN 'evaluation'
                WHEN external_session_id LIKE 'replay:%' THEN 'evaluation'
                WHEN external_session_id LIKE 'taobao:%' THEN 'channel'
                ELSE source_type
            END;
            UPDATE sessions
            SET source_reference='legacy-virtual'
            WHERE source_type='simulation' AND source_reference IS NULL;
            CREATE INDEX IF NOT EXISTS idx_sessions_tenant_source_time
                ON sessions(tenant_id, source_type, last_seen_at DESC);
            """
        )

    @staticmethod
    def _apply_v23(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS marketing_campaign_metrics (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                connector_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                campaign_id TEXT NOT NULL,
                metric_date TEXT NOT NULL,
                campaign_name TEXT NOT NULL,
                channel TEXT NOT NULL,
                objective TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('active','paused','ended')),
                spend TEXT NOT NULL,
                attributed_revenue TEXT NOT NULL,
                attributed_orders INTEGER NOT NULL,
                impressions INTEGER NOT NULL,
                clicks INTEGER NOT NULL,
                source_type TEXT NOT NULL CHECK(source_type IN ('virtual','file_import')),
                source_id TEXT,
                source_updated_at TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                version INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, connector_id, store_id, campaign_id, metric_date)
            );
            CREATE INDEX IF NOT EXISTS idx_marketing_metrics_tenant_store_date
                ON marketing_campaign_metrics(tenant_id, store_id, metric_date DESC);

            CREATE TABLE IF NOT EXISTS marketing_content_drafts (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                draft_key TEXT NOT NULL,
                store_id TEXT NOT NULL,
                content_type TEXT NOT NULL CHECK(content_type IN ('product_copy','campaign_copy','social_post')),
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                sku_ids_json TEXT NOT NULL,
                declared_prices_json TEXT NOT NULL,
                fact_check_json TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('draft','review','approved','rejected')),
                source_type TEXT NOT NULL CHECK(source_type IN ('manual','virtual')),
                source_id TEXT,
                version INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, draft_key)
            );
            CREATE INDEX IF NOT EXISTS idx_marketing_drafts_tenant_store_updated
                ON marketing_content_drafts(tenant_id, store_id, updated_at DESC);

            CREATE TABLE IF NOT EXISTS operating_expenses (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                connector_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                expense_key TEXT NOT NULL,
                occurred_on TEXT NOT NULL,
                category TEXT NOT NULL CHECK(category IN ('product_cost','advertising','platform_fee','logistics','fulfillment','refund','other')),
                amount TEXT NOT NULL,
                currency TEXT NOT NULL,
                source_type TEXT NOT NULL CHECK(source_type IN ('virtual','file_import')),
                source_id TEXT,
                source_updated_at TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                version INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, connector_id, store_id, expense_key)
            );
            CREATE INDEX IF NOT EXISTS idx_operating_expenses_tenant_store_date
                ON operating_expenses(tenant_id, store_id, occurred_on DESC);

            CREATE TABLE IF NOT EXISTS settlement_statements (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                connector_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                statement_key TEXT NOT NULL,
                period_start TEXT NOT NULL,
                period_end TEXT NOT NULL,
                gross_sales TEXT NOT NULL,
                refund_amount TEXT NOT NULL,
                fee_amount TEXT NOT NULL,
                settlement_amount TEXT NOT NULL,
                currency TEXT NOT NULL,
                source_type TEXT NOT NULL CHECK(source_type IN ('virtual','file_import')),
                source_id TEXT,
                source_updated_at TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                version INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, connector_id, store_id, statement_key)
            );
            CREATE INDEX IF NOT EXISTS idx_settlement_statements_tenant_store_period
                ON settlement_statements(tenant_id, store_id, period_end DESC);

            CREATE TABLE IF NOT EXISTS reconciliation_tasks (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                statement_id TEXT NOT NULL REFERENCES settlement_statements(id) ON DELETE CASCADE,
                store_id TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('open','reviewing','resolved','ignored')),
                expected_settlement TEXT NOT NULL,
                reported_settlement TEXT NOT NULL,
                difference_amount TEXT NOT NULL,
                tolerance_amount TEXT NOT NULL,
                note TEXT,
                record_version INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, statement_id)
            );
            CREATE INDEX IF NOT EXISTS idx_reconciliation_tasks_tenant_status
                ON reconciliation_tasks(tenant_id, status, updated_at DESC);
            """
        )

    @staticmethod
    def _apply_v24(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS staged_rollouts (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                subject_type TEXT NOT NULL CHECK(subject_type IN ('knowledge','sop')),
                subject_key TEXT NOT NULL,
                candidate_id TEXT NOT NULL,
                baseline_id TEXT,
                traffic_percentage INTEGER NOT NULL
                    CHECK(traffic_percentage BETWEEN 1 AND 100),
                rollout_salt TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('active','completed','rolled_back')),
                note TEXT,
                record_version INTEGER NOT NULL DEFAULT 1,
                created_by TEXT NOT NULL,
                completed_by TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT
            );
            CREATE UNIQUE INDEX IF NOT EXISTS idx_staged_rollouts_one_active
                ON staged_rollouts(tenant_id, subject_type, subject_key)
                WHERE status='active';
            CREATE INDEX IF NOT EXISTS idx_staged_rollouts_scope
                ON staged_rollouts(tenant_id, subject_type, status, updated_at DESC);
            """
        )

    @classmethod
    def _apply_v25(cls, conn: sqlite3.Connection) -> None:
        # v25 carries two independent additive migrations that landed on separate
        # branches: night-watch columns on release_policies and the ops assistant
        # record table. Both must run in the same pass.
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='release_policies'"
        ).fetchone()
        if exists is not None:
            # A drifted database without the table is rejected by
            # _validate_schema right after the migration pass.
            cls._ensure_column(conn, "release_policies", "night_window_start_utc", "TEXT")
            cls._ensure_column(conn, "release_policies", "night_window_end_utc", "TEXT")
            cls._ensure_column(conn, "release_policies", "night_mode", "TEXT")
            cls._ensure_column(conn, "release_policies", "sop_allowlist_json", "TEXT")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS ops_operation_records (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                dataset_key TEXT NOT NULL,
                store_id TEXT NOT NULL,
                record_date TEXT NOT NULL,
                channel TEXT NOT NULL,
                visitors INTEGER NOT NULL CHECK(visitors >= 0),
                orders INTEGER NOT NULL CHECK(orders >= 0),
                sales_amount TEXT NOT NULL,
                ad_spend TEXT NOT NULL,
                source_format TEXT NOT NULL CHECK(source_format IN ('csv','json','form')),
                source_id TEXT,
                payload_hash TEXT NOT NULL,
                version INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, dataset_key, record_date, channel)
            );
            CREATE INDEX IF NOT EXISTS idx_ops_operation_records_scope
                ON ops_operation_records(tenant_id, store_id, record_date DESC);
            """
        )

    @classmethod
    def _apply_v26(cls, conn: sqlite3.Connection) -> None:
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master "
            "WHERE type='table' AND name='competitor_observations'"
        ).fetchone()
        if exists is None:
            return
        cls._ensure_column(conn, "competitor_observations", "rating_value", "TEXT")
        cls._ensure_column(conn, "competitor_observations", "rating_scale", "TEXT")
        cls._ensure_column(conn, "competitor_observations", "sales_rank", "INTEGER")
        cls._ensure_column(conn, "competitor_observations", "rank_scope", "TEXT")

    @classmethod
    def _apply_v27(cls, conn: sqlite3.Connection) -> None:
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='messages'"
        ).fetchone()
        if exists is None:
            return
        cls._ensure_column(conn, "messages", "customer_intent", "TEXT")
        cls._ensure_column(conn, "messages", "intent_confidence", "REAL")
        cls._ensure_column(conn, "messages", "intent_method", "TEXT")

    @staticmethod
    def _apply_v28(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS creative_assets (
                asset_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                sha256 TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                width INTEGER NOT NULL CHECK(width > 0),
                height INTEGER NOT NULL CHECK(height > 0),
                storage_ref TEXT NOT NULL,
                source_ref TEXT,
                feature_schema_version TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, sha256),
                UNIQUE(tenant_id, asset_id)
            );
            CREATE INDEX IF NOT EXISTS idx_creative_assets_tenant_created
                ON creative_assets(tenant_id, created_at DESC);

            CREATE TABLE IF NOT EXISTS listing_revisions (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                connector_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                item_id TEXT NOT NULL,
                sku_id TEXT NOT NULL,
                revision_no INTEGER NOT NULL CHECK(revision_no >= 1),
                title TEXT NOT NULL,
                main_image_asset_id TEXT NOT NULL,
                sale_price TEXT NOT NULL,
                attributes_json TEXT NOT NULL,
                active_from TEXT NOT NULL,
                active_to TEXT,
                source_updated_at TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                CHECK(active_to IS NULL OR active_to > active_from),
                UNIQUE(tenant_id, connector_id, store_id, item_id, sku_id, revision_no),
                UNIQUE(tenant_id, id),
                FOREIGN KEY(tenant_id, main_image_asset_id)
                    REFERENCES creative_assets(tenant_id, asset_id)
            );
            CREATE INDEX IF NOT EXISTS idx_listing_revisions_tenant_listing_time
                ON listing_revisions(
                    tenant_id, connector_id, store_id, item_id, sku_id, active_from
                );
            CREATE TRIGGER IF NOT EXISTS trg_listing_revisions_immutable_update
            BEFORE UPDATE ON listing_revisions
            BEGIN
                SELECT RAISE(ABORT, 'listing_revision_immutable');
            END;
            CREATE TRIGGER IF NOT EXISTS trg_listing_revisions_immutable_delete
            BEFORE DELETE ON listing_revisions
            BEGIN
                SELECT RAISE(ABORT, 'listing_revision_immutable');
            END;

            CREATE TABLE IF NOT EXISTS traffic_metric_buckets (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                listing_revision_id TEXT NOT NULL,
                metric_start TEXT NOT NULL,
                metric_end TEXT NOT NULL,
                bucket_granularity TEXT NOT NULL
                    CHECK(bucket_granularity IN ('hour','day')),
                traffic_source TEXT NOT NULL,
                impressions INTEGER NOT NULL CHECK(impressions >= 0),
                clicks INTEGER NOT NULL CHECK(clicks >= 0 AND clicks <= impressions),
                visitors INTEGER NOT NULL CHECK(visitors >= 0),
                favorites INTEGER NOT NULL CHECK(favorites >= 0),
                cart_adds INTEGER NOT NULL CHECK(cart_adds >= 0),
                orders INTEGER NOT NULL CHECK(orders >= 0),
                sales_amount TEXT NOT NULL,
                ad_spend TEXT NOT NULL,
                search_impressions INTEGER NOT NULL CHECK(search_impressions >= 0),
                recommend_impressions INTEGER NOT NULL CHECK(recommend_impressions >= 0),
                data_as_of TEXT NOT NULL,
                source_id TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                quality_flags_json TEXT NOT NULL DEFAULT '[]',
                version INTEGER NOT NULL CHECK(version >= 1),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                CHECK(metric_end > metric_start),
                UNIQUE(tenant_id, source_id),
                UNIQUE(tenant_id, id),
                FOREIGN KEY(tenant_id, listing_revision_id)
                    REFERENCES listing_revisions(tenant_id, id)
            );
            CREATE INDEX IF NOT EXISTS idx_traffic_metric_buckets_revision_time
                ON traffic_metric_buckets(
                    tenant_id, listing_revision_id, metric_start, traffic_source
                );

            CREATE TABLE IF NOT EXISTS traffic_metric_quarantine (
                quarantine_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                source_id TEXT NOT NULL,
                reason_code TEXT NOT NULL CHECK(
                    reason_code IN (
                        'listing_revision_missing',
                        'listing_revision_not_found',
                        'listing_revision_ambiguous',
                        'metric_outside_revision_window'
                    )
                ),
                payload_json TEXT NOT NULL,
                data_as_of TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                version INTEGER NOT NULL CHECK(version >= 1),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, source_id),
                UNIQUE(tenant_id, quarantine_id)
            );
            CREATE INDEX IF NOT EXISTS idx_traffic_metric_quarantine_tenant_time
                ON traffic_metric_quarantine(tenant_id, data_as_of DESC, created_at DESC);

            CREATE TABLE IF NOT EXISTS traffic_experiments (
                experiment_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                sku_id TEXT NOT NULL,
                experiment_type TEXT NOT NULL CHECK(
                    experiment_type IN (
                        'aa','platform_ab','switchback','difference_in_differences'
                    )
                ),
                primary_metric TEXT NOT NULL,
                status TEXT NOT NULL CHECK(
                    status IN ('draft','ready','running','completed','paused','invalid')
                ),
                started_at TEXT NOT NULL,
                ended_at TEXT,
                control_revision_id TEXT NOT NULL,
                treatment_revision_id TEXT NOT NULL,
                minimum_exposure INTEGER NOT NULL CHECK(minimum_exposure >= 0),
                washout_window INTEGER NOT NULL CHECK(washout_window >= 0),
                analysis_policy_version TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                record_version INTEGER NOT NULL CHECK(record_version >= 1),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                CHECK(ended_at IS NULL OR ended_at > started_at),
                UNIQUE(tenant_id, experiment_id),
                FOREIGN KEY(tenant_id, control_revision_id)
                    REFERENCES listing_revisions(tenant_id, id),
                FOREIGN KEY(tenant_id, treatment_revision_id)
                    REFERENCES listing_revisions(tenant_id, id)
            );
            CREATE INDEX IF NOT EXISTS idx_traffic_experiments_tenant_scope
                ON traffic_experiments(tenant_id, store_id, sku_id, status, created_at DESC);

            CREATE TABLE IF NOT EXISTS traffic_experiment_windows (
                window_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                experiment_id TEXT NOT NULL,
                listing_revision_id TEXT NOT NULL,
                window_start TEXT NOT NULL,
                window_end TEXT NOT NULL,
                assignment TEXT NOT NULL CHECK(assignment IN ('control','treatment')),
                washout INTEGER NOT NULL CHECK(washout IN (0,1)),
                source_receipt_id TEXT,
                payload_hash TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                CHECK(window_end > window_start),
                UNIQUE(tenant_id, window_id),
                UNIQUE(tenant_id, experiment_id, window_start, window_end, assignment),
                FOREIGN KEY(tenant_id, experiment_id)
                    REFERENCES traffic_experiments(tenant_id, experiment_id),
                FOREIGN KEY(tenant_id, listing_revision_id)
                    REFERENCES listing_revisions(tenant_id, id)
            );
            CREATE UNIQUE INDEX IF NOT EXISTS idx_traffic_windows_receipt
                ON traffic_experiment_windows(tenant_id, experiment_id, source_receipt_id)
                WHERE source_receipt_id IS NOT NULL;
            CREATE INDEX IF NOT EXISTS idx_traffic_windows_experiment_time
                ON traffic_experiment_windows(tenant_id, experiment_id, window_start);

            CREATE TABLE IF NOT EXISTS traffic_analysis_runs (
                analysis_run_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                experiment_id TEXT NOT NULL,
                method TEXT NOT NULL,
                data_window_json TEXT NOT NULL,
                sample_size_json TEXT NOT NULL,
                effect_estimate_json TEXT NOT NULL,
                confidence_interval_json TEXT NOT NULL,
                evidence_json TEXT NOT NULL,
                counter_evidence_json TEXT NOT NULL,
                hypotheses_json TEXT NOT NULL,
                model_provider TEXT,
                model_name TEXT,
                prompt_version TEXT,
                analysis_code_version TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, analysis_run_id),
                FOREIGN KEY(tenant_id, experiment_id)
                    REFERENCES traffic_experiments(tenant_id, experiment_id)
            );
            CREATE INDEX IF NOT EXISTS idx_traffic_analysis_runs_experiment
                ON traffic_analysis_runs(tenant_id, experiment_id, created_at DESC);
            """
        )

    @staticmethod
    def _apply_v31(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS workspace_conversations (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                admin_id TEXT NOT NULL,
                title TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('active','archived')),
                message_count INTEGER NOT NULL DEFAULT 0 CHECK(message_count >= 0),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, id)
            );
            CREATE INDEX IF NOT EXISTS idx_workspace_conversations_owner
                ON workspace_conversations(tenant_id, admin_id, status, updated_at DESC);
            CREATE TABLE IF NOT EXISTS workspace_messages (
                id TEXT PRIMARY KEY,
                conversation_id TEXT NOT NULL,
                tenant_id TEXT NOT NULL,
                admin_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user','assistant')),
                content TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('completed','generating','incomplete')),
                trace_id TEXT,
                tool_name TEXT,
                tool_label TEXT,
                tool_summary TEXT,
                requires_confirmation INTEGER NOT NULL DEFAULT 0 CHECK(requires_confirmation IN (0,1)),
                action_summary TEXT,
                processing_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(conversation_id) REFERENCES workspace_conversations(id) ON DELETE CASCADE,
                UNIQUE(tenant_id, id)
            );
            CREATE INDEX IF NOT EXISTS idx_workspace_messages_conversation_time
                ON workspace_messages(tenant_id, conversation_id, created_at, id);
            """
        )

    @staticmethod
    def _apply_v29(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS demand_daily_facts (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                sku_id TEXT NOT NULL,
                business_date TEXT NOT NULL,
                gross_units INTEGER,
                eligible_units INTEGER,
                order_count INTEGER,
                sales_amount TEXT,
                available_stock TEXT,
                stockout_flag TEXT NOT NULL
                    CHECK(stockout_flag IN ('true','false','unknown')),
                stockout_evidence_json TEXT NOT NULL,
                price TEXT,
                promotion_flag TEXT NOT NULL
                    CHECK(promotion_flag IN ('true','false','unknown')),
                source_watermark TEXT NOT NULL,
                fact_version INTEGER NOT NULL CHECK(fact_version >= 1),
                demand_policy_version TEXT NOT NULL,
                quality_flags_json TEXT NOT NULL,
                lineage_json TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                created_at TEXT NOT NULL,
                CHECK(gross_units IS NULL OR gross_units >= 0),
                CHECK(eligible_units IS NULL OR eligible_units >= 0),
                CHECK(order_count IS NULL OR order_count >= 0),
                UNIQUE(
                    tenant_id, store_id, sku_id, business_date,
                    demand_policy_version, fact_version
                ),
                UNIQUE(tenant_id, id)
            );
            CREATE INDEX IF NOT EXISTS idx_demand_daily_facts_latest
                ON demand_daily_facts(
                    tenant_id, store_id, sku_id, business_date,
                    demand_policy_version, fact_version DESC
                );
            CREATE TRIGGER IF NOT EXISTS trg_demand_daily_facts_immutable_update
            BEFORE UPDATE ON demand_daily_facts
            BEGIN
                SELECT RAISE(ABORT, 'demand_daily_fact_immutable');
            END;
            CREATE TRIGGER IF NOT EXISTS trg_demand_daily_facts_immutable_delete
            BEFORE DELETE ON demand_daily_facts
            BEGIN
                SELECT RAISE(ABORT, 'demand_daily_fact_immutable');
            END;

            CREATE TABLE IF NOT EXISTS forecast_policies (
                policy_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                sku_id TEXT,
                horizons_json TEXT NOT NULL,
                minimum_history_days INTEGER NOT NULL CHECK(minimum_history_days >= 1),
                candidate_models_json TEXT NOT NULL,
                backtest_windows INTEGER NOT NULL CHECK(backtest_windows >= 1),
                interval_levels_json TEXT NOT NULL,
                demand_policy_version TEXT NOT NULL,
                policy_version TEXT NOT NULL,
                active_from TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(tenant_id, policy_id)
            );
            CREATE UNIQUE INDEX IF NOT EXISTS idx_forecast_policies_store_default
                ON forecast_policies(tenant_id, store_id, policy_version)
                WHERE sku_id IS NULL;
            CREATE UNIQUE INDEX IF NOT EXISTS idx_forecast_policies_sku_version
                ON forecast_policies(tenant_id, store_id, sku_id, policy_version)
                WHERE sku_id IS NOT NULL;

            CREATE TABLE IF NOT EXISTS forecast_runs (
                run_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                sku_id TEXT NOT NULL,
                training_start TEXT NOT NULL,
                training_end TEXT NOT NULL,
                data_hash TEXT NOT NULL,
                demand_policy_version TEXT NOT NULL,
                forecast_policy_version TEXT NOT NULL,
                candidate_models_json TEXT NOT NULL,
                champion_model TEXT,
                champion_reason TEXT NOT NULL,
                model_version TEXT NOT NULL,
                wape REAL,
                bias REAL,
                smape REAL,
                rmse REAL,
                forecast_horizon INTEGER NOT NULL CHECK(forecast_horizon >= 1),
                status TEXT NOT NULL
                    CHECK(status IN ('running','completed','failed','degraded')),
                created_at TEXT NOT NULL,
                CHECK(training_end >= training_start),
                UNIQUE(tenant_id, run_id)
            );
            CREATE INDEX IF NOT EXISTS idx_forecast_runs_scope
                ON forecast_runs(tenant_id, store_id, sku_id, created_at DESC);

            CREATE TABLE IF NOT EXISTS forecast_backtests (
                backtest_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                run_id TEXT NOT NULL,
                model_name TEXT NOT NULL,
                origin_date TEXT NOT NULL,
                training_start TEXT NOT NULL,
                training_end TEXT NOT NULL,
                forecast_start TEXT NOT NULL,
                forecast_end TEXT NOT NULL,
                actual_json TEXT NOT NULL,
                forecast_json TEXT NOT NULL,
                metrics_json TEXT NOT NULL,
                failure_reason TEXT,
                created_at TEXT NOT NULL,
                CHECK(training_end >= training_start),
                CHECK(forecast_end >= forecast_start),
                UNIQUE(
                    tenant_id, run_id, model_name, origin_date,
                    forecast_start, forecast_end
                ),
                UNIQUE(tenant_id, backtest_id),
                FOREIGN KEY(tenant_id, run_id)
                    REFERENCES forecast_runs(tenant_id, run_id)
            );
            CREATE INDEX IF NOT EXISTS idx_forecast_backtests_run
                ON forecast_backtests(tenant_id, run_id, model_name, origin_date);

            CREATE TABLE IF NOT EXISTS forecast_points (
                point_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                run_id TEXT NOT NULL,
                forecast_date TEXT NOT NULL,
                p50 REAL NOT NULL,
                p80 REAL NOT NULL,
                p95 REAL NOT NULL,
                created_at TEXT NOT NULL,
                CHECK(p50 <= p80 AND p80 <= p95),
                UNIQUE(tenant_id, run_id, forecast_date),
                UNIQUE(tenant_id, point_id),
                FOREIGN KEY(tenant_id, run_id)
                    REFERENCES forecast_runs(tenant_id, run_id)
            );
            CREATE INDEX IF NOT EXISTS idx_forecast_points_run_date
                ON forecast_points(tenant_id, run_id, forecast_date);

            CREATE TABLE IF NOT EXISTS forecast_anomalies (
                anomaly_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                sku_id TEXT,
                run_id TEXT,
                anomaly_type TEXT NOT NULL,
                severity TEXT NOT NULL CHECK(severity IN ('low','medium','high','critical')),
                evidence_json TEXT NOT NULL,
                resolution_status TEXT NOT NULL
                    CHECK(resolution_status IN ('open','acknowledged','resolved')),
                created_at TEXT NOT NULL,
                resolved_at TEXT,
                UNIQUE(tenant_id, anomaly_id),
                FOREIGN KEY(tenant_id, run_id)
                    REFERENCES forecast_runs(tenant_id, run_id)
            );
            CREATE INDEX IF NOT EXISTS idx_forecast_anomalies_scope
                ON forecast_anomalies(
                    tenant_id, store_id, sku_id, resolution_status, created_at DESC
                );
            """
        )

    @staticmethod
    def _apply_v30(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS inventory_planning_policies (
                policy_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                sku_id TEXT NOT NULL,
                warehouse_id TEXT,
                supplier_lead_days INTEGER NOT NULL CHECK(supplier_lead_days >= 0),
                review_period_days INTEGER NOT NULL CHECK(review_period_days >= 1),
                service_level TEXT NOT NULL,
                minimum_order_qty TEXT NOT NULL,
                order_multiple TEXT NOT NULL,
                minimum_safety_stock TEXT NOT NULL,
                maximum_stock_days INTEGER NOT NULL CHECK(maximum_stock_days >= 1),
                policy_version TEXT NOT NULL,
                active_from TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(tenant_id, policy_id),
                UNIQUE(tenant_id, policy_id, policy_version)
            );
            CREATE UNIQUE INDEX IF NOT EXISTS idx_inventory_planning_policy_default
                ON inventory_planning_policies(
                    tenant_id, store_id, sku_id, policy_version
                ) WHERE warehouse_id IS NULL;
            CREATE UNIQUE INDEX IF NOT EXISTS idx_inventory_planning_policy_warehouse
                ON inventory_planning_policies(
                    tenant_id, store_id, sku_id, warehouse_id, policy_version
                ) WHERE warehouse_id IS NOT NULL;
            CREATE TRIGGER IF NOT EXISTS trg_inventory_planning_policies_immutable_update
            BEFORE UPDATE ON inventory_planning_policies
            BEGIN
                SELECT RAISE(ABORT, 'inventory_planning_policy_immutable');
            END;
            CREATE TRIGGER IF NOT EXISTS trg_inventory_planning_policies_immutable_delete
            BEFORE DELETE ON inventory_planning_policies
            BEGIN
                SELECT RAISE(ABORT, 'inventory_planning_policy_immutable');
            END;

            CREATE TABLE IF NOT EXISTS inventory_plans (
                plan_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                sku_id TEXT NOT NULL,
                warehouse_id TEXT,
                forecast_run_id TEXT NOT NULL,
                planning_policy_id TEXT NOT NULL,
                planning_policy_version TEXT NOT NULL,
                inventory_snapshot_json TEXT NOT NULL,
                inventory_snapshot_hash TEXT NOT NULL,
                inventory_as_of TEXT NOT NULL,
                forecast_evidence_json TEXT NOT NULL,
                selected_quantile TEXT NOT NULL
                    CHECK(selected_quantile IN ('p50','p80','p95')),
                on_hand TEXT NOT NULL,
                reserved TEXT NOT NULL,
                inbound TEXT NOT NULL,
                available TEXT NOT NULL,
                reservation_shortfall TEXT NOT NULL,
                future_supply TEXT NOT NULL,
                lead_time_demand TEXT NOT NULL,
                lead_review_demand TEXT NOT NULL,
                reorder_point TEXT NOT NULL,
                target_stock TEXT NOT NULL,
                maximum_stock TEXT NOT NULL,
                recommended_order_qty TEXT,
                quantity_status TEXT NOT NULL
                    CHECK(quantity_status IN ('advisory','withheld')),
                quantity_reason TEXT,
                stockout_dates_json TEXT NOT NULL,
                risk_level TEXT NOT NULL
                    CHECK(risk_level IN ('low','medium','high','critical')),
                risk_evidence_json TEXT NOT NULL,
                overstock_risk INTEGER NOT NULL CHECK(overstock_risk IN (0, 1)),
                plan_quality TEXT NOT NULL
                    CHECK(plan_quality IN ('standard','degraded')),
                quality_issues_json TEXT NOT NULL,
                assumptions_json TEXT NOT NULL,
                allocation_boundary_json TEXT NOT NULL,
                calculation_steps_json TEXT NOT NULL,
                action_mode TEXT NOT NULL CHECK(action_mode = 'advisory_only'),
                input_hash TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(tenant_id, plan_id),
                UNIQUE(tenant_id, input_hash),
                FOREIGN KEY(tenant_id, forecast_run_id)
                    REFERENCES forecast_runs(tenant_id, run_id),
                FOREIGN KEY(
                    tenant_id, planning_policy_id, planning_policy_version
                ) REFERENCES inventory_planning_policies(
                    tenant_id, policy_id, policy_version
                ),
                CHECK(
                    (quantity_status='advisory'
                        AND recommended_order_qty IS NOT NULL
                        AND quantity_reason IS NULL)
                    OR
                    (quantity_status='withheld'
                        AND recommended_order_qty IS NULL
                        AND quantity_reason IS NOT NULL)
                )
            );
            CREATE INDEX IF NOT EXISTS idx_inventory_plans_scope
                ON inventory_plans(tenant_id, store_id, sku_id, created_at DESC);
            CREATE TRIGGER IF NOT EXISTS trg_inventory_plans_immutable_update
            BEFORE UPDATE ON inventory_plans
            BEGIN
                SELECT RAISE(ABORT, 'inventory_plan_immutable');
            END;
            CREATE TRIGGER IF NOT EXISTS trg_inventory_plans_immutable_delete
            BEFORE DELETE ON inventory_plans
            BEGIN
                SELECT RAISE(ABORT, 'inventory_plan_immutable');
            END;
            """
        )

    @classmethod
    def _apply_v32(cls, conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS store_business_calendars (
                calendar_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                timezone TEXT NOT NULL,
                record_version INTEGER NOT NULL CHECK(record_version >= 1),
                effective_from TEXT NOT NULL,
                changed_by TEXT NOT NULL,
                policy_version TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(tenant_id, calendar_id),
                UNIQUE(tenant_id, store_id, record_version),
                UNIQUE(tenant_id, store_id, effective_from)
            );
            CREATE INDEX IF NOT EXISTS idx_store_business_calendars_effective
                ON store_business_calendars(
                    tenant_id, store_id, effective_from DESC, record_version DESC
                );
            CREATE TRIGGER IF NOT EXISTS trg_store_business_calendars_immutable_update
            BEFORE UPDATE ON store_business_calendars
            BEGIN
                SELECT RAISE(ABORT, 'store_business_calendar_immutable');
            END;
            CREATE TRIGGER IF NOT EXISTS trg_store_business_calendars_immutable_delete
            BEFORE DELETE ON store_business_calendars
            BEGIN
                SELECT RAISE(ABORT, 'store_business_calendar_immutable');
            END;
            """
        )
        cls._ensure_column(
            conn, "traffic_experiments", "business_calendar_id", "TEXT"
        )
        cls._ensure_column(
            conn, "traffic_experiments", "business_calendar_version", "INTEGER"
        )
        cls._ensure_column(
            conn, "traffic_experiments", "business_timezone", "TEXT"
        )
        cls._ensure_column(
            conn,
            "traffic_experiments",
            "business_calendar_policy_version",
            "TEXT",
        )
        cls._migrate_v32_traffic_metric_identity(conn)

    @staticmethod
    def _migrate_v32_traffic_metric_identity(conn: sqlite3.Connection) -> None:
        conn.execute("DROP TABLE IF EXISTS traffic_metric_buckets_v32")
        conn.execute("DROP TABLE IF EXISTS traffic_metric_quarantine_v32")
        conn.execute(
            f"""
            CREATE TABLE traffic_metric_buckets_v32 (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                connector_id TEXT NOT NULL
                    CHECK(connector_id <> '{LEGACY_UNSCOPED_CONNECTOR_ID}'),
                listing_revision_id TEXT NOT NULL,
                metric_start TEXT NOT NULL,
                metric_end TEXT NOT NULL,
                bucket_granularity TEXT NOT NULL
                    CHECK(bucket_granularity IN ('hour','day')),
                traffic_source TEXT NOT NULL,
                impressions INTEGER NOT NULL CHECK(impressions >= 0),
                clicks INTEGER NOT NULL CHECK(clicks >= 0 AND clicks <= impressions),
                visitors INTEGER NOT NULL CHECK(visitors >= 0),
                favorites INTEGER NOT NULL CHECK(favorites >= 0),
                cart_adds INTEGER NOT NULL CHECK(cart_adds >= 0),
                orders INTEGER NOT NULL CHECK(orders >= 0),
                sales_amount TEXT NOT NULL,
                ad_spend TEXT NOT NULL,
                search_impressions INTEGER NOT NULL CHECK(search_impressions >= 0),
                recommend_impressions INTEGER NOT NULL CHECK(recommend_impressions >= 0),
                data_as_of TEXT NOT NULL,
                source_id TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                quality_flags_json TEXT NOT NULL DEFAULT '[]',
                version INTEGER NOT NULL CHECK(version >= 1),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                CHECK(metric_end > metric_start),
                UNIQUE(tenant_id, connector_id, source_id),
                UNIQUE(tenant_id, id),
                FOREIGN KEY(tenant_id, listing_revision_id)
                    REFERENCES listing_revisions(tenant_id, id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE traffic_metric_quarantine_v32 (
                quarantine_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                connector_id TEXT NOT NULL,
                source_id TEXT NOT NULL,
                reason_code TEXT NOT NULL CHECK(
                    reason_code IN (
                        'listing_revision_missing',
                        'listing_revision_not_found',
                        'listing_revision_ambiguous',
                        'metric_outside_revision_window'
                    )
                ),
                payload_json TEXT NOT NULL,
                data_as_of TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                version INTEGER NOT NULL CHECK(version >= 1),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, connector_id, source_id),
                UNIQUE(tenant_id, quarantine_id)
            )
            """
        )

        missing_revision = conn.execute(
            """
            SELECT b.id
            FROM traffic_metric_buckets AS b
            LEFT JOIN listing_revisions AS r
              ON r.tenant_id=b.tenant_id AND r.id=b.listing_revision_id
            WHERE r.id IS NULL OR r.connector_id IS NULL OR r.connector_id=''
            LIMIT 1
            """
        ).fetchone()
        if missing_revision is not None:
            raise ValueError("metric_revision_identity_missing")
        conn.execute(
            """
            INSERT INTO traffic_metric_buckets_v32(
                id, tenant_id, connector_id, listing_revision_id,
                metric_start, metric_end, bucket_granularity, traffic_source,
                impressions, clicks, visitors, favorites, cart_adds, orders,
                sales_amount, ad_spend, search_impressions, recommend_impressions,
                data_as_of, source_id, payload_hash, quality_flags_json, version,
                created_at, updated_at
            )
            SELECT
                b.id, b.tenant_id, r.connector_id, b.listing_revision_id,
                b.metric_start, b.metric_end, b.bucket_granularity, b.traffic_source,
                b.impressions, b.clicks, b.visitors, b.favorites, b.cart_adds, b.orders,
                b.sales_amount, b.ad_spend, b.search_impressions,
                b.recommend_impressions, b.data_as_of, b.source_id, b.payload_hash,
                b.quality_flags_json, b.version, b.created_at, b.updated_at
            FROM traffic_metric_buckets AS b
            JOIN listing_revisions AS r
              ON r.tenant_id=b.tenant_id AND r.id=b.listing_revision_id
            """
        )

        quarantine_rows = conn.execute(
            "SELECT * FROM traffic_metric_quarantine ORDER BY quarantine_id"
        ).fetchall()
        for sqlite_row in quarantine_rows:
            row = dict(sqlite_row)
            try:
                payload = json.loads(str(row["payload_json"]))
            except (TypeError, json.JSONDecodeError) as exc:
                raise ValueError("metric_quarantine_payload_invalid") from exc
            if not isinstance(payload, dict):
                raise ValueError("metric_quarantine_payload_invalid")
            frozen_connector = payload.get("connector_id")
            if frozen_connector in (None, ""):
                connector_id = LEGACY_UNSCOPED_CONNECTOR_ID
            elif isinstance(frozen_connector, str):
                connector_id = frozen_connector
            else:
                raise ValueError("metric_quarantine_connector_invalid")
            conn.execute(
                """
                INSERT INTO traffic_metric_quarantine_v32(
                    quarantine_id, tenant_id, connector_id, source_id,
                    reason_code, payload_json, data_as_of, payload_hash,
                    version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["quarantine_id"],
                    row["tenant_id"],
                    connector_id,
                    row["source_id"],
                    row["reason_code"],
                    row["payload_json"],
                    row["data_as_of"],
                    row["payload_hash"],
                    row["version"],
                    row["created_at"],
                    row["updated_at"],
                ),
            )

        for old_table, new_table in (
            ("traffic_metric_buckets", "traffic_metric_buckets_v32"),
            ("traffic_metric_quarantine", "traffic_metric_quarantine_v32"),
        ):
            old_count = conn.execute(
                f"SELECT COUNT(*) FROM {old_table}"
            ).fetchone()[0]
            new_count = conn.execute(
                f"SELECT COUNT(*) FROM {new_table}"
            ).fetchone()[0]
            if old_count != new_count:
                raise ValueError("metric_identity_migration_count_mismatch")
            evidence_mismatch = conn.execute(
                f"""
                SELECT 1
                FROM {old_table} AS old
                LEFT JOIN {new_table} AS new
                  ON new.tenant_id=old.tenant_id
                 AND new.{('id' if old_table == 'traffic_metric_buckets' else 'quarantine_id')}=
                     old.{('id' if old_table == 'traffic_metric_buckets' else 'quarantine_id')}
                WHERE new.payload_hash IS NULL
                   OR new.payload_hash<>old.payload_hash
                   OR new.version<>old.version
                LIMIT 1
                """
            ).fetchone()
            if evidence_mismatch is not None:
                raise ValueError("metric_identity_migration_evidence_mismatch")

        if conn.execute(
            "PRAGMA foreign_key_check(traffic_metric_buckets_v32)"
        ).fetchone() is not None:
            raise ValueError("metric_identity_migration_foreign_key_mismatch")
        state_conflict = conn.execute(
            """
            SELECT 1
            FROM traffic_metric_buckets_v32 AS accepted
            JOIN traffic_metric_quarantine_v32 AS quarantined
              ON quarantined.tenant_id=accepted.tenant_id
             AND quarantined.connector_id=accepted.connector_id
             AND quarantined.source_id=accepted.source_id
            LIMIT 1
            """
        ).fetchone()
        if state_conflict is not None:
            raise ValueError("metric_identity_state_conflict")

        try:
            conn.execute("DROP TABLE traffic_metric_buckets")
            conn.execute(
                "ALTER TABLE traffic_metric_buckets_v32 RENAME TO traffic_metric_buckets"
            )
            conn.execute("DROP TABLE traffic_metric_quarantine")
            conn.execute(
                """
                ALTER TABLE traffic_metric_quarantine_v32
                RENAME TO traffic_metric_quarantine
                """
            )
        except sqlite3.OperationalError as exc:
            raise RuntimeError("database schema validation failed") from exc
        conn.execute(
            """
            CREATE INDEX idx_traffic_metric_buckets_revision_time
            ON traffic_metric_buckets(
                tenant_id, listing_revision_id, metric_start, traffic_source
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX idx_traffic_metric_quarantine_tenant_time
            ON traffic_metric_quarantine(
                tenant_id, data_as_of DESC, created_at DESC
            )
            """
        )

    @staticmethod
    def _apply_v33(conn: sqlite3.Connection) -> None:
        # 占号裁定：本 PR 迁移从 v31 改 v33（v31 归 PR #11，v32 归 F-322）。
        # 语义：本 PR 的两块迁移合入 v33——P0-2 检索日志落 SQLite（原 v30 被
        # main 的 inventory_planning 占用后并入本号）+ knowledge_key active
        # 唯一索引（防 Wiki 编辑与资产重导产生双份 active）。
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS retrieval_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                tenant_id TEXT NOT NULL DEFAULT '',
                store_id TEXT NOT NULL DEFAULT '',
                query TEXT NOT NULL DEFAULT '',
                hits INTEGER NOT NULL DEFAULT 0,
                guard_blocks INTEGER NOT NULL DEFAULT 0,
                guard_scope_block INTEGER NOT NULL DEFAULT 0,
                memory_recalled INTEGER NOT NULL DEFAULT 0,
                latency_ms REAL NOT NULL DEFAULT 0.0,
                failed INTEGER NOT NULL DEFAULT 0,
                source TEXT NOT NULL DEFAULT 'graph',
                event_type TEXT NOT NULL DEFAULT 'normal'
            );
            CREATE INDEX IF NOT EXISTS idx_retrieval_logs_ts
                ON retrieval_logs(ts DESC);
            CREATE INDEX IF NOT EXISTS idx_retrieval_logs_event
                ON retrieval_logs(event_type, ts DESC);
            """
        )
        # P1-1 知识键唯一性：同一 (tenant_id, knowledge_key) 只允许**一行 active**。
        # 防止 Wiki 编辑（kg- 键空间）与资产导入重导产生双份 active 知识；
        # 保留多版本语义（candidate/retired 可并存，revise 新版本 + 旧 active 共存）。
        # 防御：knowledge 表缺失（schema_migrations 撒谎场景）时跳过，
        # 由 _validate_schema 统一兜底报"schema validation failed"。
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='knowledge'"
        ).fetchone()
        if exists is None:
            return
        # 建索引前先清理历史重复 active（若有）：同一 (tenant_id, knowledge_key)
        # 保留最新一行 active，其余置 retired——否则唯一索引抛 IntegrityError，
        # 生产库迁移直接崩溃。COALESCE 使 NULL 租户（全局行）也参与去重。
        conn.execute(
            """
            UPDATE knowledge SET status='retired', effective_to=COALESCE(effective_to, created_at)
            WHERE status='active' AND id NOT IN (
                SELECT id FROM (
                    SELECT id, ROW_NUMBER() OVER (
                        PARTITION BY COALESCE(tenant_id, ''), knowledge_key
                        ORDER BY version DESC, updated_at DESC, rowid DESC
                    ) AS rn
                    FROM knowledge
                    WHERE status='active' AND knowledge_key IS NOT NULL
                ) WHERE rn = 1
            )
            """
        )
        conn.executescript(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_knowledge_key_unique
                ON knowledge(COALESCE(tenant_id, ''), knowledge_key)
                WHERE knowledge_key IS NOT NULL AND status='active';
            """
        )

    @staticmethod
    def _apply_v34(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS readonly_import_manifests (
                import_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                source_kind TEXT NOT NULL
                    CHECK(source_kind IN ('actual','manual','demo')),
                source_system TEXT NOT NULL,
                report_type TEXT NOT NULL,
                report_period TEXT NOT NULL,
                exported_at TEXT NOT NULL,
                imported_at TEXT NOT NULL,
                schema_fingerprint TEXT NOT NULL
                    CHECK(length(schema_fingerprint) = 64),
                content_digest TEXT NOT NULL
                    CHECK(length(content_digest) = 64),
                mapping_version TEXT NOT NULL,
                accepted_rows INTEGER NOT NULL CHECK(accepted_rows >= 0),
                quarantined_rows INTEGER NOT NULL CHECK(quarantined_rows >= 0),
                rejected_rows INTEGER NOT NULL CHECK(rejected_rows >= 0),
                data_as_of TEXT,
                references_json TEXT NOT NULL,
                quality_json TEXT NOT NULL,
                payload_hash TEXT NOT NULL CHECK(length(payload_hash) = 64),
                UNIQUE(tenant_id, import_id),
                UNIQUE(tenant_id, store_id, import_id),
                UNIQUE(tenant_id, store_id, import_id, source_kind),
                UNIQUE(
                    tenant_id, store_id, source_kind, source_system, report_type,
                    report_period, mapping_version, exported_at
                ),
                CHECK(accepted_rows + quarantined_rows + rejected_rows > 0)
            );
            CREATE INDEX IF NOT EXISTS idx_readonly_import_manifests_scope
                ON readonly_import_manifests(
                    tenant_id, store_id, source_kind, exported_at DESC
                );

            CREATE TABLE IF NOT EXISTS readonly_field_evidence (
                evidence_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                field_key TEXT NOT NULL,
                scope TEXT NOT NULL,
                evidence_state TEXT NOT NULL
                    CHECK(evidence_state IN ('actual','manual','demo','missing')),
                reason TEXT NOT NULL,
                data_as_of TEXT,
                source_reference TEXT,
                import_id TEXT,
                payload_hash TEXT NOT NULL CHECK(length(payload_hash) = 64),
                created_at TEXT NOT NULL,
                UNIQUE(tenant_id, evidence_id),
                FOREIGN KEY(tenant_id, store_id, import_id, evidence_state)
                    REFERENCES readonly_import_manifests(
                        tenant_id, store_id, import_id, source_kind
                    ),
                CHECK(
                    (evidence_state = 'missing'
                        AND import_id IS NULL
                        AND data_as_of IS NULL
                        AND source_reference IS NULL)
                    OR
                    (evidence_state IN ('actual','manual','demo')
                        AND import_id IS NOT NULL)
                )
            );
            CREATE INDEX IF NOT EXISTS idx_readonly_field_evidence_scope
                ON readonly_field_evidence(
                    tenant_id, store_id, evidence_state, field_key, scope,
                    created_at DESC
                );

            CREATE TABLE IF NOT EXISTS readonly_import_row_issues (
                issue_id TEXT PRIMARY KEY,
                import_id TEXT NOT NULL,
                tenant_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                row_number INTEGER NOT NULL CHECK(row_number >= 1),
                disposition TEXT NOT NULL
                    CHECK(disposition IN ('quarantined','rejected')),
                reason TEXT NOT NULL,
                field_keys_json TEXT NOT NULL,
                raw_row_digest TEXT NOT NULL CHECK(length(raw_row_digest) = 64),
                created_at TEXT NOT NULL,
                UNIQUE(tenant_id, issue_id),
                UNIQUE(import_id, row_number),
                FOREIGN KEY(tenant_id, store_id, import_id)
                    REFERENCES readonly_import_manifests(
                        tenant_id, store_id, import_id
                    )
            );
            CREATE INDEX IF NOT EXISTS idx_readonly_import_row_issues_scope
                ON readonly_import_row_issues(
                    tenant_id, store_id, import_id, row_number
                );

            CREATE TRIGGER IF NOT EXISTS trg_readonly_import_manifests_immutable_update
            BEFORE UPDATE ON readonly_import_manifests
            BEGIN
                SELECT RAISE(ABORT, 'readonly_import_manifest_immutable');
            END;
            CREATE TRIGGER IF NOT EXISTS trg_readonly_import_manifests_immutable_delete
            BEFORE DELETE ON readonly_import_manifests
            BEGIN
                SELECT RAISE(ABORT, 'readonly_import_manifest_immutable');
            END;
            CREATE TRIGGER IF NOT EXISTS trg_readonly_field_evidence_immutable_update
            BEFORE UPDATE ON readonly_field_evidence
            BEGIN
                SELECT RAISE(ABORT, 'readonly_field_evidence_immutable');
            END;
            CREATE TRIGGER IF NOT EXISTS trg_readonly_field_evidence_immutable_delete
            BEFORE DELETE ON readonly_field_evidence
            BEGIN
                SELECT RAISE(ABORT, 'readonly_field_evidence_immutable');
            END;
            CREATE TRIGGER IF NOT EXISTS trg_readonly_import_row_issues_immutable_update
            BEFORE UPDATE ON readonly_import_row_issues
            BEGIN
                SELECT RAISE(ABORT, 'readonly_import_row_issue_immutable');
            END;
            CREATE TRIGGER IF NOT EXISTS trg_readonly_import_row_issues_immutable_delete
            BEFORE DELETE ON readonly_import_row_issues
            BEGIN
                SELECT RAISE(ABORT, 'readonly_import_row_issue_immutable');
            END;
            """
        )

    @staticmethod
    def _apply_v35(conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS readonly_canonical_products (
                canonical_product_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                internal_part_number TEXT NOT NULL,
                merchant_code TEXT,
                title TEXT NOT NULL,
                normalized_title TEXT NOT NULL,
                source_kind TEXT NOT NULL
                    CHECK(source_kind IN ('actual','manual','demo')),
                source_reference TEXT,
                policy_version TEXT NOT NULL,
                payload_hash TEXT NOT NULL CHECK(length(payload_hash) = 64),
                created_at TEXT NOT NULL,
                UNIQUE(tenant_id, canonical_product_id),
                UNIQUE(tenant_id, store_id, canonical_product_id),
                UNIQUE(tenant_id, store_id, internal_part_number)
            );
            CREATE INDEX IF NOT EXISTS idx_readonly_canonical_products_scope
                ON readonly_canonical_products(
                    tenant_id, store_id, merchant_code, normalized_title
                );

            CREATE TABLE IF NOT EXISTS readonly_product_mapping_events (
                event_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                connector_id TEXT NOT NULL,
                sku_id TEXT NOT NULL,
                mapping_version INTEGER NOT NULL CHECK(mapping_version >= 1),
                expected_version INTEGER NOT NULL CHECK(expected_version >= 0),
                event_type TEXT NOT NULL
                    CHECK(event_type IN ('confirmed','revoked')),
                canonical_product_id TEXT NOT NULL,
                item_id TEXT,
                merchant_code TEXT,
                decision_key TEXT NOT NULL,
                reason TEXT NOT NULL,
                actor_ref TEXT NOT NULL,
                source_import_id TEXT,
                supersedes_event_id TEXT,
                policy_version TEXT NOT NULL,
                payload_hash TEXT NOT NULL CHECK(length(payload_hash) = 64),
                created_at TEXT NOT NULL,
                UNIQUE(tenant_id, event_id),
                UNIQUE(tenant_id, store_id, event_id),
                UNIQUE(
                    tenant_id, store_id, connector_id, sku_id, mapping_version
                ),
                UNIQUE(tenant_id, store_id, decision_key),
                FOREIGN KEY(tenant_id, store_id, canonical_product_id)
                    REFERENCES readonly_canonical_products(
                        tenant_id, store_id, canonical_product_id
                    ),
                FOREIGN KEY(tenant_id, store_id, source_import_id)
                    REFERENCES readonly_import_manifests(
                        tenant_id, store_id, import_id
                    ),
                FOREIGN KEY(tenant_id, store_id, supersedes_event_id)
                    REFERENCES readonly_product_mapping_events(
                        tenant_id, store_id, event_id
                    ),
                CHECK(
                    (mapping_version = 1 AND supersedes_event_id IS NULL)
                    OR
                    (mapping_version > 1 AND supersedes_event_id IS NOT NULL)
                )
            );
            CREATE INDEX IF NOT EXISTS idx_readonly_product_mapping_events_scope
                ON readonly_product_mapping_events(
                    tenant_id, store_id, connector_id, sku_id,
                    mapping_version DESC
                );

            CREATE TABLE IF NOT EXISTS readonly_product_reconciliation_runs (
                run_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                data_scope TEXT NOT NULL
                    CHECK(data_scope IN ('operational','demo','all')),
                policy_version TEXT NOT NULL,
                input_digest TEXT NOT NULL CHECK(length(input_digest) = 64),
                mapping_snapshot_digest TEXT NOT NULL
                    CHECK(length(mapping_snapshot_digest) = 64),
                total_rows INTEGER NOT NULL CHECK(total_rows >= 1),
                matched_rows INTEGER NOT NULL CHECK(matched_rows >= 0),
                ambiguous_rows INTEGER NOT NULL CHECK(ambiguous_rows >= 0),
                unmapped_rows INTEGER NOT NULL CHECK(unmapped_rows >= 0),
                rejected_rows INTEGER NOT NULL CHECK(rejected_rows >= 0),
                payload_hash TEXT NOT NULL CHECK(length(payload_hash) = 64),
                created_at TEXT NOT NULL,
                UNIQUE(tenant_id, run_id),
                UNIQUE(tenant_id, store_id, run_id),
                UNIQUE(
                    tenant_id, store_id, policy_version, input_digest,
                    mapping_snapshot_digest
                ),
                CHECK(
                    total_rows = matched_rows + ambiguous_rows
                        + unmapped_rows + rejected_rows
                )
            );
            CREATE INDEX IF NOT EXISTS idx_readonly_product_reconciliation_runs_scope
                ON readonly_product_reconciliation_runs(
                    tenant_id, store_id, created_at DESC, run_id DESC
                );

            CREATE TABLE IF NOT EXISTS readonly_product_reconciliation_rows (
                row_id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                tenant_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                row_number INTEGER NOT NULL CHECK(row_number >= 1),
                source_domain TEXT NOT NULL
                    CHECK(source_domain IN ('catalog','inventory','order','unknown')),
                source_reference TEXT,
                connector_id TEXT,
                sku_id TEXT,
                item_id TEXT,
                merchant_code TEXT,
                terminal_status TEXT NOT NULL
                    CHECK(terminal_status IN (
                        'matched','ambiguous','unmapped','rejected'
                    )),
                canonical_product_id TEXT,
                internal_part_number TEXT,
                reason TEXT NOT NULL,
                candidate_product_ids_json TEXT NOT NULL,
                evidence_keys_json TEXT NOT NULL,
                input_digest TEXT NOT NULL CHECK(length(input_digest) = 64),
                created_at TEXT NOT NULL,
                UNIQUE(run_id, row_number),
                FOREIGN KEY(tenant_id, store_id, run_id)
                    REFERENCES readonly_product_reconciliation_runs(
                        tenant_id, store_id, run_id
                    ),
                FOREIGN KEY(tenant_id, store_id, canonical_product_id)
                    REFERENCES readonly_canonical_products(
                        tenant_id, store_id, canonical_product_id
                    ),
                CHECK(
                    (terminal_status = 'matched'
                        AND canonical_product_id IS NOT NULL
                        AND internal_part_number IS NOT NULL)
                    OR
                    (terminal_status <> 'matched'
                        AND canonical_product_id IS NULL
                        AND internal_part_number IS NULL)
                )
            );
            CREATE INDEX IF NOT EXISTS idx_readonly_product_reconciliation_rows_scope
                ON readonly_product_reconciliation_rows(
                    tenant_id, store_id, run_id, row_number
                );

            CREATE TRIGGER IF NOT EXISTS trg_readonly_canonical_products_immutable_update
            BEFORE UPDATE ON readonly_canonical_products
            BEGIN
                SELECT RAISE(ABORT, 'readonly_canonical_product_immutable');
            END;
            CREATE TRIGGER IF NOT EXISTS trg_readonly_canonical_products_immutable_delete
            BEFORE DELETE ON readonly_canonical_products
            BEGIN
                SELECT RAISE(ABORT, 'readonly_canonical_product_immutable');
            END;
            CREATE TRIGGER IF NOT EXISTS trg_readonly_product_mapping_events_immutable_update
            BEFORE UPDATE ON readonly_product_mapping_events
            BEGIN
                SELECT RAISE(ABORT, 'readonly_product_mapping_event_immutable');
            END;
            CREATE TRIGGER IF NOT EXISTS trg_readonly_product_mapping_events_immutable_delete
            BEFORE DELETE ON readonly_product_mapping_events
            BEGIN
                SELECT RAISE(ABORT, 'readonly_product_mapping_event_immutable');
            END;
            CREATE TRIGGER IF NOT EXISTS trg_readonly_product_reconciliation_runs_immutable_update
            BEFORE UPDATE ON readonly_product_reconciliation_runs
            BEGIN
                SELECT RAISE(ABORT, 'readonly_product_reconciliation_run_immutable');
            END;
            CREATE TRIGGER IF NOT EXISTS trg_readonly_product_reconciliation_runs_immutable_delete
            BEFORE DELETE ON readonly_product_reconciliation_runs
            BEGIN
                SELECT RAISE(ABORT, 'readonly_product_reconciliation_run_immutable');
            END;
            CREATE TRIGGER IF NOT EXISTS trg_readonly_product_reconciliation_rows_immutable_update
            BEFORE UPDATE ON readonly_product_reconciliation_rows
            BEGIN
                SELECT RAISE(ABORT, 'readonly_product_reconciliation_row_immutable');
            END;
            CREATE TRIGGER IF NOT EXISTS trg_readonly_product_reconciliation_rows_immutable_delete
            BEFORE DELETE ON readonly_product_reconciliation_rows
            BEGIN
                SELECT RAISE(ABORT, 'readonly_product_reconciliation_row_immutable');
            END;
            """
        )

    @classmethod
    def _apply_v37(cls, conn: sqlite3.Connection) -> None:
        # v36 is reserved by M9-R and intentionally has no implementation here.
        # Existing inventory rows remain readable: the two source projection
        # columns are nullable until a richer warehouse import supplies them.
        cls._ensure_column(conn, "inventory_balances", "available_on_hand", "TEXT")
        cls._ensure_column(conn, "inventory_balances", "outbound_available", "TEXT")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS commerce_warehouse_master (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                connector_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                warehouse_id TEXT NOT NULL,
                warehouse_name TEXT NOT NULL,
                warehouse_category TEXT,
                source_id TEXT,
                source_updated_at TEXT NOT NULL,
                payload_hash TEXT NOT NULL CHECK(length(payload_hash) = 64),
                version INTEGER NOT NULL DEFAULT 1 CHECK(version >= 1),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, connector_id, store_id, warehouse_id)
            );
            CREATE INDEX IF NOT EXISTS idx_commerce_warehouse_master_scope
                ON commerce_warehouse_master(tenant_id, store_id, warehouse_id);

            CREATE TABLE IF NOT EXISTS commerce_product_master (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                connector_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                sku_id TEXT NOT NULL,
                product_name TEXT NOT NULL,
                spec_model TEXT,
                unit TEXT,
                english_name TEXT,
                shelf TEXT,
                dimensions_cm TEXT,
                carton_size TEXT,
                quantity_per_carton TEXT,
                unit_weight_kg TEXT,
                carton_weight_kg TEXT,
                packaging_requirements TEXT,
                location TEXT,
                reference_cost TEXT,
                source_id TEXT,
                source_updated_at TEXT NOT NULL,
                payload_hash TEXT NOT NULL CHECK(length(payload_hash) = 64),
                version INTEGER NOT NULL DEFAULT 1 CHECK(version >= 1),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(tenant_id, connector_id, store_id, sku_id)
            );
            CREATE INDEX IF NOT EXISTS idx_commerce_product_master_scope
                ON commerce_product_master(tenant_id, store_id, sku_id);
            """
        )

    @staticmethod
    def _ensure_column(conn: sqlite3.Connection, table: str, column: str, declaration: str) -> None:
        columns = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
        if column not in columns:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {declaration}")

    @staticmethod
    def _validate_schema(conn: sqlite3.Connection) -> None:
        required = {
            "inventory_balances": {
                "tenant_id", "connector_id", "store_id", "warehouse_id", "sku_id",
                "on_hand", "reserved", "inbound", "average_daily_sales",
                "available_on_hand", "outbound_available", "source_id",
                "source_updated_at", "payload_hash", "version",
            },
            "commerce_warehouse_master": {
                "tenant_id", "connector_id", "store_id", "warehouse_id",
                "warehouse_name", "warehouse_category", "source_id",
                "source_updated_at", "payload_hash", "version",
            },
            "commerce_product_master": {
                "tenant_id", "connector_id", "store_id", "sku_id", "product_name",
                "spec_model", "unit", "english_name", "shelf", "dimensions_cm",
                "carton_size", "quantity_per_carton", "unit_weight_kg",
                "carton_weight_kg", "packaging_requirements", "location",
                "reference_cost", "source_id", "source_updated_at", "payload_hash",
                "version",
            },
            "sessions": {"tenant_id", "source_type", "source_reference"},
            "marketing_campaign_metrics": {
                "tenant_id", "connector_id", "store_id", "campaign_id", "metric_date",
                "spend", "attributed_revenue", "source_type", "payload_hash", "version",
            },
            "marketing_content_drafts": {
                "tenant_id", "draft_key", "store_id", "fact_check_json", "status", "version",
            },
            "operating_expenses": {
                "tenant_id", "connector_id", "store_id", "expense_key", "category", "amount",
                "source_type", "payload_hash", "version",
            },
            "settlement_statements": {
                "tenant_id", "connector_id", "store_id", "statement_key", "settlement_amount",
                "source_type", "payload_hash", "version",
            },
            "reconciliation_tasks": {
                "tenant_id", "statement_id", "status", "difference_amount", "record_version",
            },
            "knowledge": {"knowledge_key", "layer", "review_status", "record_version"},
            "ops_operation_records": {
                "tenant_id", "dataset_key", "store_id", "record_date", "channel",
                "visitors", "orders", "sales_amount", "ad_spend", "source_format",
                "payload_hash", "version",
            },
            "readonly_canonical_products": {
                "tenant_id", "store_id", "internal_part_number", "merchant_code",
                "normalized_title", "source_kind", "policy_version", "payload_hash",
            },
            "readonly_product_mapping_events": {
                "tenant_id", "store_id", "connector_id", "sku_id", "mapping_version",
                "expected_version",
                "event_type", "canonical_product_id", "supersedes_event_id",
                "policy_version", "payload_hash",
            },
            "readonly_product_reconciliation_runs": {
                "tenant_id", "store_id", "data_scope", "policy_version", "input_digest",
                "mapping_snapshot_digest", "total_rows", "matched_rows",
                "ambiguous_rows", "unmapped_rows", "rejected_rows", "payload_hash",
            },
            "readonly_product_reconciliation_rows": {
                "tenant_id", "store_id", "run_id", "row_number", "source_domain",
                "terminal_status", "canonical_product_id", "internal_part_number",
                "reason", "candidate_product_ids_json", "evidence_keys_json", "input_digest",
            },
            "creative_assets": {
                "asset_id", "tenant_id", "sha256", "mime_type", "width", "height",
                "storage_ref", "source_ref", "feature_schema_version", "payload_hash",
                "created_at", "updated_at",
            },
            "listing_revisions": {
                "id", "tenant_id", "connector_id", "store_id", "item_id", "sku_id",
                "revision_no", "title", "main_image_asset_id", "sale_price",
                "attributes_json", "active_from", "active_to", "source_updated_at",
                "payload_hash", "created_at", "updated_at",
            },
            "store_business_calendars": {
                "calendar_id", "tenant_id", "store_id", "timezone",
                "record_version", "effective_from", "changed_by",
                "policy_version", "payload_hash", "created_at",
            },
            "traffic_metric_buckets": {
                "id", "tenant_id", "connector_id", "listing_revision_id",
                "metric_start", "metric_end",
                "bucket_granularity", "traffic_source", "impressions", "clicks",
                "visitors", "favorites", "cart_adds", "orders", "sales_amount",
                "ad_spend", "search_impressions", "recommend_impressions", "data_as_of",
                "source_id", "payload_hash", "quality_flags_json", "version",
                "created_at", "updated_at",
            },
            "traffic_metric_quarantine": {
                "quarantine_id", "tenant_id", "connector_id", "source_id", "reason_code",
                "payload_json", "data_as_of", "payload_hash", "version",
                "created_at", "updated_at",
            },
            "traffic_experiments": {
                "experiment_id", "tenant_id", "store_id", "sku_id", "experiment_type",
                "primary_metric", "status", "started_at", "ended_at",
                "control_revision_id", "treatment_revision_id", "minimum_exposure",
                "washout_window", "analysis_policy_version", "payload_hash",
                "record_version", "business_calendar_id",
                "business_calendar_version", "business_timezone",
                "business_calendar_policy_version", "created_at", "updated_at",
            },
            "traffic_experiment_windows": {
                "window_id", "tenant_id", "experiment_id", "listing_revision_id",
                "window_start", "window_end", "assignment", "washout",
                "source_receipt_id", "payload_hash", "created_at", "updated_at",
            },
            "traffic_analysis_runs": {
                "analysis_run_id", "tenant_id", "experiment_id", "method",
                "data_window_json", "sample_size_json", "effect_estimate_json",
                "confidence_interval_json", "evidence_json", "counter_evidence_json",
                "hypotheses_json", "model_provider", "model_name", "prompt_version",
                "analysis_code_version", "payload_hash", "created_at", "updated_at",
            },
            "demand_daily_facts": {
                "id", "tenant_id", "store_id", "sku_id", "business_date",
                "gross_units", "eligible_units", "order_count", "sales_amount",
                "available_stock", "stockout_flag", "stockout_evidence_json",
                "price", "promotion_flag",
                "source_watermark", "fact_version", "demand_policy_version",
                "quality_flags_json", "lineage_json", "payload_hash", "created_at",
            },
            "forecast_policies": {
                "policy_id", "tenant_id", "store_id", "sku_id", "horizons_json",
                "minimum_history_days", "candidate_models_json", "backtest_windows",
                "interval_levels_json", "demand_policy_version", "policy_version",
                "active_from", "created_at",
            },
            "forecast_runs": {
                "run_id", "tenant_id", "store_id", "sku_id", "training_start",
                "training_end", "data_hash", "demand_policy_version",
                "forecast_policy_version", "candidate_models_json", "champion_model",
                "champion_reason", "model_version", "wape", "bias", "smape", "rmse",
                "forecast_horizon", "status", "created_at",
            },
            "forecast_backtests": {
                "backtest_id", "tenant_id", "run_id", "model_name", "origin_date",
                "training_start", "training_end", "forecast_start", "forecast_end",
                "actual_json", "forecast_json", "metrics_json", "failure_reason",
                "created_at",
            },
            "forecast_points": {
                "point_id", "tenant_id", "run_id", "forecast_date", "p50", "p80",
                "p95", "created_at",
            },
            "forecast_anomalies": {
                "anomaly_id", "tenant_id", "store_id", "sku_id", "run_id",
                "anomaly_type", "severity", "evidence_json", "resolution_status",
                "created_at", "resolved_at",
            },
            "inventory_planning_policies": {
                "policy_id", "tenant_id", "store_id", "sku_id", "warehouse_id",
                "supplier_lead_days", "review_period_days", "service_level",
                "minimum_order_qty", "order_multiple", "minimum_safety_stock",
                "maximum_stock_days", "policy_version", "active_from", "created_at",
            },
            "inventory_plans": {
                "plan_id", "tenant_id", "store_id", "sku_id", "warehouse_id",
                "forecast_run_id", "planning_policy_id", "planning_policy_version",
                "inventory_snapshot_json", "inventory_snapshot_hash",
                "inventory_as_of", "forecast_evidence_json", "selected_quantile",
                "on_hand", "reserved", "inbound", "available",
                "reservation_shortfall", "future_supply",
                "lead_time_demand", "lead_review_demand", "reorder_point",
                "target_stock", "maximum_stock", "recommended_order_qty",
                "quantity_status", "quantity_reason", "stockout_dates_json",
                "risk_level", "risk_evidence_json", "overstock_risk",
                "plan_quality", "quality_issues_json", "assumptions_json",
                "allocation_boundary_json", "calculation_steps_json", "action_mode",
                "input_hash", "created_at",
            },
            "readonly_import_manifests": {
                "import_id", "tenant_id", "store_id", "source_kind",
                "source_system", "report_type", "report_period",
                "exported_at", "imported_at", "schema_fingerprint",
                "content_digest", "mapping_version", "accepted_rows",
                "quarantined_rows", "rejected_rows", "data_as_of",
                "references_json", "quality_json", "payload_hash",
            },
            "readonly_field_evidence": {
                "evidence_id", "tenant_id", "store_id", "field_key",
                "scope", "evidence_state", "reason", "data_as_of",
                "source_reference", "import_id", "payload_hash",
                "created_at",
            },
            "readonly_import_row_issues": {
                "issue_id", "import_id", "tenant_id", "store_id",
                "row_number", "disposition", "reason",
                "field_keys_json", "raw_row_digest", "created_at",
            },
            "staged_rollouts": {
                "tenant_id", "subject_type", "subject_key", "candidate_id",
                "traffic_percentage", "rollout_salt", "status", "record_version",
            },
            "release_policies": {
                "tenant_id", "release_key", "mode", "traffic_percentage",
                "rollout_salt", "night_window_start_utc", "night_window_end_utc",
                "night_mode", "sop_allowlist_json",
            },
            "competitor_observations": {
                "tenant_id",
                "connector_id",
                "store_id",
                "subject_sku",
                "competitor_sku",
                "payload_hash",
                "entity_match_id",
            },
            "sop_definitions": {"tenant_id", "sop_key", "current_active_version"},
            "sop_versions": {"definition_id", "version", "dsl_json", "status"},
            "sop_runs": {
                "tenant_id",
                "sop_version_id",
                "status",
                "current_step_index",
                "record_version",
                "updated_at",
                "last_error",
            },
            "sop_step_runs": {
                "tenant_id",
                "run_id",
                "step_id",
                "step_index",
                "operation",
                "capability",
                "status",
                "attempt_count",
                "max_attempts",
                "input_hash",
                "idempotency_key",
                "result_json",
                "postcondition_met",
                "compensation_tool",
                "compensation_input_hash",
                "compensation_idempotency_key",
                "compensation_result_json",
                "compensation_error_code",
                "compensation_attempt_count",
                "requires_approval",
                "record_version",
            },
            "competitive_monitors": {
                "tenant_id",
                "store_id",
                "subject_sku",
                "enabled",
                "undercut_threshold_percent",
                "price_drop_threshold_percent",
                "stale_after_hours",
                "include_estimates",
                "require_approved_match",
                "record_version",
            },
            "competitive_entity_matches": {
                "tenant_id",
                "connector_id",
                "store_id",
                "subject_sku",
                "competitor_sku",
                "source_id",
                "score",
                "recommended_status",
                "status",
                "payload_hash",
                "record_version",
            },
            "competitive_match_decisions": {
                "tenant_id",
                "match_id",
                "from_status",
                "to_status",
                "match_record_version",
                "actor",
                "note",
            },
            "competitive_signals": {
                "tenant_id",
                "match_id",
                "entity_role",
                "signal_type",
                "aspect",
                "summary_redacted",
                "sample_size",
                "source_id",
                "payload_hash",
            },
            "competitive_alerts": {
                "tenant_id",
                "monitor_id",
                "store_id",
                "subject_sku",
                "competitor_sku",
                "alert_code",
                "severity",
                "status",
                "evidence_key",
                "occurrence_count",
                "record_version",
            },
            "context_snapshots": {
                "tenant_id",
                "session_id",
                "trace_id",
                "stage",
                "sequence",
                "parent_snapshot_id",
                "context_version",
                "request_hash",
                "bundle_json",
                "evidence_json",
                "conflicts_json",
                "missing_json",
                "readiness",
                "checksum",
            },
            "agent_invocations": {
                "tenant_id",
                "client_id",
                "session_id",
                "idempotency_key",
                "request_hash",
                "trace_id",
                "assistant_message_id",
                "status",
                "response_json",
                "attempt_count",
            },
            "channel_agent_jobs": {
                "tenant_id",
                "platform",
                "shop_id",
                "conversation_id",
                "event_id",
                "status",
                "stage",
                "release_id",
                "release_mode",
                "action",
                "agent_invocation_id",
                "reply_draft_id",
                "outbox_id",
                "attempt_count",
                "max_attempts",
                "next_attempt_at",
                "lease_owner",
                "lease_until",
                "record_version",
            },
            "messages": {
                "tenant_id",
                "client_id",
                "redacted",
                "context_snapshot_id",
                "customer_intent",
                "intent_confidence",
                "intent_method",
            },
            "workspace_conversations": {
                "id", "tenant_id", "admin_id", "title", "status", "message_count",
                "created_at", "updated_at",
            },
"workspace_messages": {
"id", "conversation_id", "tenant_id", "admin_id", "role", "content",
"status", "trace_id", "tool_name", "tool_label", "tool_summary",
"requires_confirmation", "action_summary", "processing_json", "created_at", "updated_at",
},
            "qa_results": {"tenant_id", "issues_json", "review_status", "record_version"},
            "channel_reply_drafts": {"outbox_id", "record_version", "status"},
            "channel_outbox": {
                "delivery_state",
                "source_event_id",
                "payload_ciphertext",
                "max_attempts",
                "next_attempt_at",
                "lease_owner",
                "lease_until",
                "dispatch_started_at",
                "dead_letter_at",
                "reconciled_at",
                "record_version",
            },
            "release_policies": {
                "tenant_id",
                "release_key",
                "version",
                "mode",
                "traffic_percentage",
                "status",
                "evaluation_passed",
                "latest_evaluation_run_id",
                "record_version",
            },
            "release_replay_runs": {
                "tenant_id",
                "release_id",
                "dataset_hash",
                "status",
                "severe_errors",
            },
            "release_observations": {
                "tenant_id",
                "release_id",
                "assignment_bucket",
                "action",
                "severe",
            },
            "evaluation_suites": {
                "tenant_id",
                "suite_key",
                "version",
                "previous_suite_id",
                "source_type",
                "required_scenarios_json",
                "thresholds_json",
                "status",
                "dataset_hash",
                "case_count",
                "latest_run_id",
                "record_version",
            },
            "evaluation_cases": {
                "tenant_id",
                "suite_id",
                "case_key",
                "scenario",
                "turns_json",
                "case_hash",
                "input_redacted",
            },
            "evaluation_runs": {
                "tenant_id",
                "suite_id",
                "release_id",
                "baseline_run_id",
                "run_key",
                "request_hash",
                "status",
                "runner_version",
                "dataset_hash",
                "metrics_json",
                "gate_json",
                "release_gate_applied",
                "release_gate_error",
            },
            "evaluation_case_results": {
                "tenant_id",
                "run_id",
                "case_id",
                "case_key",
                "scenario",
                "passed",
                "severe",
                "violations_json",
                "actual_json",
            },
            "handoff_queues": {
                "tenant_id",
                "queue_key",
                "status",
                "default_priority",
                "first_response_sla_minutes",
                "resolution_sla_minutes",
                "max_active_per_operator",
                "escalation_queue_id",
                "match_reasons_json",
                "match_intents_json",
                "match_risk_levels_json",
                "routing_order",
                "record_version",
            },
            "handoff_tasks": {
                "tenant_id",
                "queue_id",
                "priority",
                "sla_first_response_at",
                "sla_resolution_at",
                "acknowledged_at",
                "started_at",
                "review_started_at",
                "escalated_at",
                "escalation_level",
                "escalation_reason",
                "version",
            },
            "handoff_task_events": {
                "tenant_id",
                "handoff_id",
                "event_type",
                "from_status",
                "to_status",
                "from_queue_id",
                "to_queue_id",
                "from_assignee",
                "to_assignee",
                "task_version",
                "actor",
                "note_redacted",
            },
            "handoff_operator_profiles": {
                "tenant_id",
                "admin_id",
                "display_name",
                "status",
                "presence",
                "max_active_tasks",
                "skills_json",
                "record_version",
                "dispatch_mode",
                "schedule_mode",
                "presence_version",
                "presence_session_id",
                "presence_sequence",
                "presence_updated_at",
                "presence_expires_at",
            },
            "handoff_operator_queue_memberships": {
                "operator_profile_id",
                "tenant_id",
                "queue_id",
                "skill_level",
                "is_primary",
            },
            "handoff_operator_shifts": {
                "tenant_id",
                "operator_profile_id",
                "starts_at",
                "ends_at",
                "status",
                "record_version",
            },
            "handoff_dispatch_jobs": {
                "tenant_id",
                "handoff_id",
                "queue_id",
                "priority",
                "status",
                "attempt_count",
                "available_at",
                "lease_owner",
                "lease_expires_at",
                "assigned_to",
                "last_error",
                "record_version",
            },
            "handoff_dispatch_alerts": {
                "tenant_id",
                "handoff_id",
                "queue_id",
                "status",
                "reason",
                "occurrence_count",
                "detail_json",
                "record_version",
            },
        }
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        issues: list[str] = []
        for table, expected_columns in required.items():
            if table not in tables:
                issues.append(f"missing table {table}")
                continue
            actual_columns = {
                row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
            }
            missing = sorted(expected_columns - actual_columns)
            if missing:
                issues.append(f"{table} missing columns {','.join(missing)}")
        if issues:
            raise RuntimeError("database schema validation failed: " + "; ".join(issues))

    def schema_version(self) -> int:
        with self.connect() as conn:
            row = conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()
        return int(row[0] or 0)

    def audit(
        self,
        event_type: str,
        actor: str,
        subject_id: str | None,
        detail: dict[str, Any],
        tenant_id: str | None = None,
    ) -> str:
        event_id = f"audit-{uuid.uuid4().hex}"
        with self._write_lock, self.connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_log(
                    id, event_type, actor, subject_id, detail_json, created_at, tenant_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    event_type,
                    actor,
                    subject_id,
                    json.dumps(detail, ensure_ascii=False),
                    utc_now(),
                    tenant_id,
                ),
            )
        return event_id

    def create_workspace_conversation(
        self, *, tenant_id: str, admin_id: str, title: str
    ) -> dict[str, Any]:
        now = utc_now()
        conversation = {
            "id": f"workspace:{uuid.uuid4().hex}",
            "tenant_id": tenant_id,
            "admin_id": admin_id,
            "title": title,
            "status": "active",
            "message_count": 0,
            "created_at": now,
            "updated_at": now,
        }
        with self._write_lock, self.connect() as conn:
            conn.execute(
                """INSERT INTO workspace_conversations
                (id, tenant_id, admin_id, title, status, message_count, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                tuple(conversation.values()),
            )
        return conversation

    def list_workspace_conversations(
        self, *, tenant_id: str, admin_id: str, limit: int = 20
    ) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """SELECT id, title, status, message_count, created_at, updated_at
                FROM workspace_conversations
                WHERE tenant_id=? AND admin_id=?
                ORDER BY updated_at DESC, id DESC LIMIT ?""",
                (tenant_id, admin_id, max(1, min(limit, 100))),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_workspace_conversation(
        self, *, tenant_id: str, admin_id: str, conversation_id: str
    ) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                """SELECT id, title, status, message_count, created_at, updated_at
                FROM workspace_conversations WHERE id=? AND tenant_id=? AND admin_id=?""",
                (conversation_id, tenant_id, admin_id),
            ).fetchone()
        return dict(row) if row else None

    def update_workspace_conversation_title(
        self, *, tenant_id: str, admin_id: str, conversation_id: str, title: str
    ) -> None:
        with self._write_lock, self.connect() as conn:
            conn.execute(
                """UPDATE workspace_conversations SET title=?, updated_at=?
                WHERE id=? AND tenant_id=? AND admin_id=?""",
                (title, utc_now(), conversation_id, tenant_id, admin_id),
            )

    def update_workspace_conversation(
        self,
        *,
        tenant_id: str,
        admin_id: str,
        conversation_id: str,
        title: str | None = None,
        status: str | None = None,
    ) -> dict[str, Any]:
        if status is not None and status not in {"active", "archived"}:
            raise ValueError("workspace_conversation_status_invalid")
        with self._write_lock, self.connect() as conn:
            row = conn.execute(
                """SELECT * FROM workspace_conversations
                   WHERE id=? AND tenant_id=? AND admin_id=?""",
                (conversation_id, tenant_id, admin_id),
            ).fetchone()
            if row is None:
                raise KeyError("workspace_conversation_not_found")
            updated_at = utc_now()
            if title is not None:
                conn.execute(
                    """UPDATE workspace_conversations SET title=?, updated_at=?
                       WHERE id=? AND tenant_id=? AND admin_id=?""",
                    (title, updated_at, conversation_id, tenant_id, admin_id),
                )
            if status is not None:
                conn.execute(
                    """UPDATE workspace_conversations SET status=?, updated_at=?
                       WHERE id=? AND tenant_id=? AND admin_id=?""",
                    (status, updated_at, conversation_id, tenant_id, admin_id),
                )
            updated = conn.execute(
                """SELECT * FROM workspace_conversations
                   WHERE id=? AND tenant_id=? AND admin_id=?""",
                (conversation_id, tenant_id, admin_id),
            ).fetchone()
        return dict(updated)

    def append_workspace_message(
        self, *, tenant_id: str, admin_id: str, conversation_id: str,
        role: str, content: str, status: str = "completed", trace_id: str | None = None,
        processing: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        meta = metadata or {}
        message = {
            "id": f"workspace-message:{uuid.uuid4().hex}",
            "conversation_id": conversation_id,
            "tenant_id": tenant_id,
            "admin_id": admin_id,
            "role": role,
            "content": content,
            "status": status,
            "trace_id": trace_id,
            "tool_name": meta.get("tool_name"),
            "tool_label": meta.get("tool_label"),
            "tool_summary": meta.get("tool_summary"),
            "requires_confirmation": 1 if meta.get("requires_confirmation") else 0,
            "action_summary": meta.get("action_summary"),
            "processing_json": json.dumps(processing or {}, ensure_ascii=False),
            "created_at": utc_now(),
        }
        with self._write_lock, self.connect() as conn:
            owner = conn.execute(
                "SELECT 1 FROM workspace_conversations WHERE id=? AND tenant_id=? AND admin_id=?",
                (conversation_id, tenant_id, admin_id),
            ).fetchone()
            if owner is None:
                raise KeyError("workspace_conversation_not_found")
            conn.execute(
                """INSERT INTO workspace_messages
                (id, conversation_id, tenant_id, admin_id, role, content, status,
                 trace_id, tool_name, tool_label, tool_summary,
                 requires_confirmation, action_summary,
                 processing_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (*message.values(), message["created_at"]),
            )
            conn.execute(
                """UPDATE workspace_conversations SET message_count=message_count+1, updated_at=?
                WHERE id=? AND tenant_id=? AND admin_id=?""",
                (message["created_at"], conversation_id, tenant_id, admin_id),
            )
        message["processing"] = processing or {}
        message.pop("processing_json")
        message["requires_confirmation"] = bool(message["requires_confirmation"])
        message["updated_at"] = message["created_at"]
        return message

    def get_workspace_message(
        self,
        *,
        tenant_id: str,
        admin_id: str,
        conversation_id: str,
        message_id: str,
    ) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                """SELECT * FROM workspace_messages
                   WHERE id=? AND tenant_id=? AND admin_id=? AND conversation_id=?""",
                (message_id, tenant_id, admin_id, conversation_id),
            ).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["processing"] = json.loads(result.pop("processing_json") or "{}")
        result["requires_confirmation"] = bool(result["requires_confirmation"])
        return result

    def update_workspace_message(
        self,
        *,
        tenant_id: str,
        admin_id: str,
        conversation_id: str,
        message_id: str,
        status: str,
        content: str | None = None,
        processing: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if status not in {"completed", "generating", "incomplete"}:
            raise ValueError("workspace_message_status_invalid")
        with self._write_lock, self.connect() as conn:
            row = conn.execute(
                """SELECT 1 FROM workspace_messages
                   WHERE id=? AND tenant_id=? AND admin_id=? AND conversation_id=?""",
                (message_id, tenant_id, admin_id, conversation_id),
            ).fetchone()
            if row is None:
                raise KeyError("workspace_message_not_found")
            updated_at = utc_now()
            if content is not None:
                conn.execute(
                    """UPDATE workspace_messages SET status=?, content=?, updated_at=?
                       WHERE id=? AND tenant_id=? AND admin_id=? AND conversation_id=?""",
                    (status, content, updated_at, message_id, tenant_id, admin_id, conversation_id),
                )
            else:
                conn.execute(
                    """UPDATE workspace_messages SET status=?, updated_at=?
                       WHERE id=? AND tenant_id=? AND admin_id=? AND conversation_id=?""",
                    (status, updated_at, message_id, tenant_id, admin_id, conversation_id),
                )
            if processing is not None:
                conn.execute(
                    """UPDATE workspace_messages SET processing_json=?, updated_at=?
                       WHERE id=? AND tenant_id=? AND admin_id=? AND conversation_id=?""",
                    (
                        json.dumps(processing, ensure_ascii=False),
                        updated_at,
                        message_id,
                        tenant_id,
                        admin_id,
                        conversation_id,
                    ),
                )
            if metadata is not None:
                metadata_columns = {
                    "trace_id": "trace_id",
                    "tool_name": "tool_name",
                    "tool_label": "tool_label",
                    "tool_summary": "tool_summary",
                    "requires_confirmation": "requires_confirmation",
                    "action_summary": "action_summary",
                }
                assignments: list[str] = []
                values: list[Any] = []
                for key, column in metadata_columns.items():
                    if key not in metadata:
                        continue
                    value = metadata[key]
                    if key == "requires_confirmation":
                        value = 1 if value else 0
                    assignments.append(f"{column}=?")
                    values.append(value)
                if assignments:
                    conn.execute(
                        f"""UPDATE workspace_messages
                           SET {', '.join(assignments)}, updated_at=?
                           WHERE id=? AND tenant_id=? AND admin_id=? AND conversation_id=?""",
                        (
                            *values,
                            updated_at,
                            message_id,
                            tenant_id,
                            admin_id,
                            conversation_id,
                        ),
                    )
        return self.get_workspace_message(
            tenant_id=tenant_id,
            admin_id=admin_id,
            conversation_id=conversation_id,
            message_id=message_id,
        )

    def recover_stale_generating(
        self, *, tenant_id: str, admin_id: str, conversation_id: str
    ) -> int:
        with self._write_lock, self.connect() as conn:
            cursor = conn.execute(
                """UPDATE workspace_messages SET status='incomplete', updated_at=?
                   WHERE tenant_id=? AND admin_id=? AND conversation_id=?
                   AND status='generating'""",
                (utc_now(), tenant_id, admin_id, conversation_id),
            )
            return cursor.rowcount

    def list_workspace_messages(
        self, *, tenant_id: str, admin_id: str, conversation_id: str, limit: int = 100
    ) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """SELECT id, conversation_id, role, content, status, trace_id,
                          tool_name, tool_label, tool_summary, requires_confirmation,
                          action_summary, processing_json, created_at, updated_at
                FROM (
                    SELECT id, conversation_id, role, content, status, trace_id,
                           tool_name, tool_label, tool_summary, requires_confirmation,
                           action_summary, processing_json, created_at, updated_at, rowid
                    FROM workspace_messages
                    WHERE conversation_id=? AND tenant_id=? AND admin_id=?
                    ORDER BY created_at DESC, rowid DESC LIMIT ?
                ) ORDER BY created_at ASC, rowid ASC""",
                (conversation_id, tenant_id, admin_id, max(1, min(limit, 500))),
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["processing"] = json.loads(item.pop("processing_json") or "{}")
            item["requires_confirmation"] = bool(item["requires_confirmation"])
            result.append(item)
        return result

    def recent_assistant_route_reasons(
        self, session_id: str, limit: int = 2
    ) -> list[str]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT route_reason FROM messages
                WHERE session_id=? AND role='assistant'
                ORDER BY created_at DESC, id DESC LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()
        return [str(row["route_reason"]) for row in rows if row["route_reason"]]

    def recent_messages(self, session_id: str, limit: int) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT role, content, created_at FROM messages
                WHERE session_id = ? ORDER BY created_at DESC, rowid DESC LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()
        return [dict(row) for row in reversed(rows)]

    def paginated_messages(
        self,
        session_id: str,
        cursor: str | None,
        limit: int,
        *,
        tenant_id: str,
        subject_hash: str,
    ) -> dict[str, Any]:
        decoded_cursor: tuple[str, str] | None = None
        if cursor:
            try:
                if "|" in cursor:
                    # Keep old composite cursors readable. A bare query string
                    # decodes the legacy UTC offset's '+' as a space.
                    raw_cursor = cursor
                    if "T" in raw_cursor and "+" not in raw_cursor:
                        raw_cursor = re.sub(
                            r" (?=\d{2}:\d{2}\|)", "+", raw_cursor, count=1
                        )
                else:
                    padding = "=" * (-len(cursor) % 4)
                    raw_cursor = base64.b64decode(
                        cursor + padding,
                        altchars=b"-_",
                        validate=True,
                    ).decode("utf-8")
                created_at, message_id = raw_cursor.rsplit("|", 1)
                datetime.fromisoformat(created_at)
                if created_at and message_id:
                    decoded_cursor = (created_at, message_id)
            except (binascii.Error, TypeError, UnicodeDecodeError, ValueError):
                decoded_cursor = None

        page_limit = max(1, min(100, limit))
        conditions = [
            "m.session_id=?",
            "s.tenant_id=?",
            "s.subject_hash=?",
        ]
        params: list[Any] = [session_id, tenant_id, subject_hash]
        if decoded_cursor is not None:
            conditions.append(
                "(m.created_at > ? OR (m.created_at = ? AND m.id > ?))"
            )
            params.extend(
                [
                    decoded_cursor[0],
                    decoded_cursor[0],
                    decoded_cursor[1],
                ]
            )
        with self.connect() as conn:
            rows = conn.execute(
                f"""
                SELECT m.id, m.trace_id, m.role, m.content, m.intent,
                       m.risk_level, m.route_reason, m.sources_json,
                       m.model_fallback, m.redacted, m.context_snapshot_id,
                       m.customer_intent, m.intent_confidence, m.intent_method,
                       m.created_at
                FROM messages m
                JOIN sessions s ON s.id=m.session_id
                WHERE {' AND '.join(conditions)}
                ORDER BY m.created_at, m.id
                LIMIT ?
                """,
                (*params, page_limit + 1),
            ).fetchall()

        has_more = len(rows) > page_limit
        page_rows = rows[:page_limit]
        items = [dict(row) for row in page_rows]
        next_cursor = None
        if has_more and page_rows:
            raw_cursor = f"{page_rows[-1]['created_at']}|{page_rows[-1]['id']}"
            next_cursor = base64.urlsafe_b64encode(raw_cursor.encode("utf-8")).decode(
                "ascii"
            ).rstrip("=")
        return {
            "items": items,
            "next_cursor": next_cursor,
            "limit": page_limit,
        }

    def get_message_pair(
        self, assistant_message_id: str, tenant_id: str | None = None
    ) -> tuple[dict[str, Any], dict[str, Any]] | None:
        with self.connect() as conn:
            query = "SELECT * FROM messages WHERE id = ? AND role = 'assistant'"
            params: tuple[Any, ...] = (assistant_message_id,)
            if tenant_id is not None:
                query += " AND tenant_id = ?"
                params = (assistant_message_id, tenant_id)
            assistant = conn.execute(query, params).fetchone()
            if assistant is None:
                return None
            user = conn.execute(
                """
                SELECT * FROM messages
                WHERE session_id = ? AND role = 'user' AND created_at <= ?
                ORDER BY created_at DESC LIMIT 1
                """,
                (assistant["session_id"], assistant["created_at"]),
            ).fetchone()
        if user is None:
            return None
        return dict(user), dict(assistant)

    def resolve_session(
        self,
        *,
        tenant_id: str,
        client_id: str,
        external_session_id: str,
        subject_hash: str,
        source_type: str = "api",
        source_reference: str | None = None,
    ) -> str:
        if source_type not in SESSION_SOURCE_TYPES:
            raise SessionScopeError(
                "invalid session source type", code="invalid_session_source"
            )
        if source_reference is not None and len(source_reference) > 128:
            raise SessionScopeError(
                "session source reference is too long", code="invalid_session_source"
            )
        with self._write_lock, self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE tenant_id=? AND external_session_id=?",
                (tenant_id, external_session_id),
            ).fetchone()
            if row is not None:
                if row["subject_hash"] != subject_hash or row["client_id"] != client_id:
                    raise SessionScopeError(
                        "session id is already bound to another authenticated scope",
                        code="session_scope_conflict",
                    )
                if row["source_type"] != source_type:
                    raise SessionScopeError(
                        "session id is already bound to another source type",
                        code="session_source_conflict",
                    )
                if row["source_reference"] != source_reference:
                    raise SessionScopeError(
                        "session id is already bound to another source reference",
                        code="session_source_conflict",
                    )
                if row["status"] != "active":
                    raise SessionScopeError("session is closed", code="session_closed")
                conn.execute("UPDATE sessions SET last_seen_at=? WHERE id=?", (utc_now(), row["id"]))
                return str(row["id"])

            session_id = f"session-{uuid.uuid4().hex}"
            now = utc_now()
            conn.execute(
                """
                INSERT INTO sessions(
                    id, tenant_id, external_session_id, subject_hash, client_id,
                    status, created_at, last_seen_at, source_type, source_reference
                ) VALUES (?, ?, ?, ?, ?, 'active', ?, ?, ?, ?)
                """,
                (
                    session_id,
                    tenant_id,
                    external_session_id,
                    subject_hash,
                    client_id,
                    now,
                    now,
                    source_type,
                    source_reference,
                ),
            )
            return session_id

    def external_session_id(self, internal_session_id: str) -> str:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT external_session_id FROM sessions WHERE id=?", (internal_session_id,)
            ).fetchone()
        return str(row[0]) if row else "unknown"

    def record_metric(
        self,
        *,
        trace_id: str,
        tenant_id: str,
        session_id: str,
        intent: str,
        route_reason: str,
        success: bool,
        model_fallback: bool,
        requires_human: bool,
        duration_ms: float,
    ) -> None:
        with self._write_lock, self.connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO request_metrics VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    trace_id,
                    tenant_id,
                    session_id,
                    intent,
                    route_reason,
                    int(success),
                    int(model_fallback),
                    int(requires_human),
                    duration_ms,
                    utc_now(),
                ),
            )

    def metric_summary(
        self, tenant_id: str | None = None, *, scope: str = "all"
    ) -> dict[str, Any]:
        if scope not in SESSION_SCOPES:
            raise ValueError("invalid session scope")
        if scope == "operational":
            scope_condition = "(s.id IS NULL OR s.source_type NOT IN ('simulation','evaluation'))"
        elif scope == "simulation":
            scope_condition = "s.source_type='simulation'"
        elif scope == "evaluation":
            scope_condition = "s.source_type='evaluation'"
        else:
            scope_condition = "1=1"
        conditions = [scope_condition]
        params: list[Any] = []
        if tenant_id:
            conditions.append("r.tenant_id=?")
            params.append(tenant_id)
        with self.connect() as conn:
            rows = conn.execute(
                f"""
                SELECT r.duration_ms, r.success, r.model_fallback, r.requires_human
                FROM request_metrics r LEFT JOIN sessions s ON s.id=r.session_id
                WHERE {' AND '.join(conditions)}
                """,
                tuple(params),
            ).fetchall()
        durations = sorted(float(row["duration_ms"]) for row in rows)
        total = len(rows)
        p95_index = max(0, min(total - 1, math.ceil(total * 0.95) - 1)) if total else 0
        return {
            "requests": total,
            "success_rate": round(sum(row["success"] for row in rows) / total, 4) if total else None,
            "model_fallback_rate": round(sum(row["model_fallback"] for row in rows) / total, 4)
            if total
            else None,
            "human_handoff_rate": round(sum(row["requires_human"] for row in rows) / total, 4)
            if total
            else None,
            "latency_ms_avg": round(sum(durations) / total, 2) if total else None,
            "latency_ms_p95": round(durations[p95_index], 2) if total else None,
        }
