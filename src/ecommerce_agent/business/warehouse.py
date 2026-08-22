from __future__ import annotations

import json
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..database import Database, utc_now
from .source_versioning import canonical_source_time, decide_write, payload_digest


class WarehouseMasterUpsert(BaseModel):
    model_config = ConfigDict(extra="forbid")

    connector_id: str = Field(min_length=1, max_length=128)
    store_id: str = Field(min_length=1, max_length=128)
    warehouse_id: str = Field(min_length=1, max_length=128)
    warehouse_name: str = Field(min_length=1, max_length=256)
    warehouse_category: str | None = Field(default=None, max_length=256)
    source_updated_at: datetime
    source_id: str | None = Field(default=None, max_length=256)

    @field_validator("source_updated_at")
    @classmethod
    def require_aware_source_time(cls, value: datetime) -> datetime:
        canonical_source_time(value)
        return value


class WarehouseProductUpsert(BaseModel):
    model_config = ConfigDict(extra="forbid")

    connector_id: str = Field(min_length=1, max_length=128)
    store_id: str = Field(min_length=1, max_length=128)
    sku_id: str = Field(min_length=1, max_length=128)
    product_name: str = Field(min_length=1, max_length=500)
    spec_model: str | None = Field(default=None, max_length=500)
    unit: str | None = Field(default=None, max_length=64)
    english_name: str | None = Field(default=None, max_length=500)
    shelf: str | None = Field(default=None, max_length=256)
    dimensions_cm: str | None = Field(default=None, max_length=256)
    carton_size: str | None = Field(default=None, max_length=256)
    quantity_per_carton: Decimal | None = Field(default=None, ge=0)
    unit_weight_kg: Decimal | None = Field(default=None, ge=0)
    carton_weight_kg: Decimal | None = Field(default=None, ge=0)
    packaging_requirements: str | None = Field(default=None, max_length=1000)
    location: str | None = Field(default=None, max_length=256)
    reference_cost: Decimal | None = Field(default=None, ge=0)
    source_updated_at: datetime
    source_id: str | None = Field(default=None, max_length=256)

    @field_validator("source_updated_at")
    @classmethod
    def require_aware_source_time(cls, value: datetime) -> datetime:
        canonical_source_time(value)
        return value


def _decimal_text(value: Decimal | None) -> str | None:
    return None if value is None else format(value, "f")


class WarehouseMasterService:
    def __init__(self, db: Database):
        self.db = db

    def upsert(self, tenant_id: str, value: WarehouseMasterUpsert) -> dict[str, Any]:
        payload = value.model_dump(mode="json")
        source_time = canonical_source_time(value.source_updated_at)
        payload["source_updated_at"] = source_time
        payload_hash = payload_digest(payload)
        now = utc_now()
        write_status = "applied"
        with self.db._write_lock, self.db.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute(
                """
                SELECT id, version, source_updated_at, payload_hash
                FROM commerce_warehouse_master
                WHERE tenant_id=? AND connector_id=? AND store_id=? AND warehouse_id=?
                """,
                (tenant_id, value.connector_id, value.store_id, value.warehouse_id),
            ).fetchone()
            master_id = str(existing["id"]) if existing else f"warehouse-{uuid.uuid4().hex}"
            version = 1
            if existing is not None:
                decision = decide_write(
                    existing_source_time=str(existing["source_updated_at"]),
                    existing_payload_hash=str(existing["payload_hash"]),
                    incoming_source_time=source_time,
                    incoming_payload_hash=payload_hash,
                )
                if decision == "idempotent":
                    write_status = "idempotent"
                version = int(existing["version"]) + (0 if write_status == "idempotent" else 1)
            if write_status == "applied":
                conn.execute(
                    """
                    INSERT INTO commerce_warehouse_master(
                        id, tenant_id, connector_id, store_id, warehouse_id,
                        warehouse_name, warehouse_category, source_id,
                        source_updated_at, payload_hash, version, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(tenant_id, connector_id, store_id, warehouse_id)
                    DO UPDATE SET
                        warehouse_name=excluded.warehouse_name,
                        warehouse_category=excluded.warehouse_category,
                        source_id=excluded.source_id,
                        source_updated_at=excluded.source_updated_at,
                        payload_hash=excluded.payload_hash,
                        version=excluded.version,
                        updated_at=excluded.updated_at
                    """,
                    (
                        master_id,
                        tenant_id,
                        value.connector_id,
                        value.store_id,
                        value.warehouse_id,
                        value.warehouse_name,
                        value.warehouse_category,
                        value.source_id,
                        source_time,
                        payload_hash,
                        version,
                        now,
                        now,
                    ),
                )
        result = self._row_by_id(tenant_id, master_id)
        result["write_status"] = write_status
        return result

    def list(
        self,
        tenant_id: str,
        *,
        store_id: str | None = None,
        warehouse_id: str | None = None,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        conditions = ["tenant_id=?"]
        params: list[Any] = [tenant_id]
        if store_id:
            conditions.append("store_id=?")
            params.append(store_id)
        if warehouse_id:
            conditions.append("warehouse_id=?")
            params.append(warehouse_id)
        params.append(limit)
        with self.db.connect() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM commerce_warehouse_master
                WHERE {' AND '.join(conditions)}
                ORDER BY warehouse_id LIMIT ?
                """,
                tuple(params),
            ).fetchall()
        return [self._view(dict(row)) for row in rows]

    def _row_by_id(self, tenant_id: str, master_id: str) -> dict[str, Any]:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM commerce_warehouse_master WHERE tenant_id=? AND id=?",
                (tenant_id, master_id),
            ).fetchone()
        if row is None:
            raise ValueError("warehouse_master_not_found")
        return self._view(dict(row))

    @staticmethod
    def _view(row: dict[str, Any]) -> dict[str, Any]:
        return {key: row[key] for key in (
            "id", "tenant_id", "connector_id", "store_id", "warehouse_id",
            "warehouse_name", "warehouse_category", "source_id",
            "source_updated_at", "version", "created_at", "updated_at",
        )}


class WarehouseProductService:
    def __init__(self, db: Database):
        self.db = db

    def upsert(self, tenant_id: str, value: WarehouseProductUpsert) -> dict[str, Any]:
        payload = value.model_dump(mode="json")
        source_time = canonical_source_time(value.source_updated_at)
        payload["source_updated_at"] = source_time
        payload_hash = payload_digest(payload)
        now = utc_now()
        write_status = "applied"
        with self.db._write_lock, self.db.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute(
                """
                SELECT id, version, source_updated_at, payload_hash
                FROM commerce_product_master
                WHERE tenant_id=? AND connector_id=? AND store_id=? AND sku_id=?
                """,
                (tenant_id, value.connector_id, value.store_id, value.sku_id),
            ).fetchone()
            master_id = str(existing["id"]) if existing else f"product-{uuid.uuid4().hex}"
            version = 1
            if existing is not None:
                decision = decide_write(
                    existing_source_time=str(existing["source_updated_at"]),
                    existing_payload_hash=str(existing["payload_hash"]),
                    incoming_source_time=source_time,
                    incoming_payload_hash=payload_hash,
                )
                if decision == "idempotent":
                    write_status = "idempotent"
                version = int(existing["version"]) + (0 if write_status == "idempotent" else 1)
            if write_status == "applied":
                conn.execute(
                    """
                    INSERT INTO commerce_product_master(
                        id, tenant_id, connector_id, store_id, sku_id, product_name,
                        spec_model, unit, english_name, shelf, dimensions_cm, carton_size,
                        quantity_per_carton, unit_weight_kg, carton_weight_kg,
                        packaging_requirements, location, reference_cost, source_id,
                        source_updated_at, payload_hash, version, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(tenant_id, connector_id, store_id, sku_id)
                    DO UPDATE SET
                        product_name=excluded.product_name, spec_model=excluded.spec_model,
                        unit=excluded.unit, english_name=excluded.english_name,
                        shelf=excluded.shelf, dimensions_cm=excluded.dimensions_cm,
                        carton_size=excluded.carton_size,
                        quantity_per_carton=excluded.quantity_per_carton,
                        unit_weight_kg=excluded.unit_weight_kg,
                        carton_weight_kg=excluded.carton_weight_kg,
                        packaging_requirements=excluded.packaging_requirements,
                        location=excluded.location, reference_cost=excluded.reference_cost,
                        source_id=excluded.source_id, source_updated_at=excluded.source_updated_at,
                        payload_hash=excluded.payload_hash, version=excluded.version,
                        updated_at=excluded.updated_at
                    """,
                    (
                        master_id, tenant_id, value.connector_id, value.store_id, value.sku_id,
                        value.product_name, value.spec_model, value.unit, value.english_name,
                        value.shelf, value.dimensions_cm, value.carton_size,
                        _decimal_text(value.quantity_per_carton), _decimal_text(value.unit_weight_kg),
                        _decimal_text(value.carton_weight_kg), value.packaging_requirements,
                        value.location, _decimal_text(value.reference_cost), value.source_id,
                        source_time, payload_hash, version, now, now,
                    ),
                )
        result = self._row_by_id(tenant_id, master_id)
        result["write_status"] = write_status
        return result

    def list(
        self,
        tenant_id: str,
        *,
        store_id: str | None = None,
        sku_id: str | None = None,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        conditions = ["tenant_id=?"]
        params: list[Any] = [tenant_id]
        if store_id:
            conditions.append("store_id=?")
            params.append(store_id)
        if sku_id:
            conditions.append("sku_id=?")
            params.append(sku_id)
        params.append(limit)
        with self.db.connect() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM commerce_product_master
                WHERE {' AND '.join(conditions)}
                ORDER BY sku_id LIMIT ?
                """,
                tuple(params),
            ).fetchall()
        return [self._view(dict(row)) for row in rows]

    def _row_by_id(self, tenant_id: str, master_id: str) -> dict[str, Any]:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM commerce_product_master WHERE tenant_id=? AND id=?",
                (tenant_id, master_id),
            ).fetchone()
        if row is None:
            raise ValueError("warehouse_product_not_found")
        return self._view(dict(row))

    @staticmethod
    def _view(row: dict[str, Any]) -> dict[str, Any]:
        result = {key: row[key] for key in (
            "id", "tenant_id", "connector_id", "store_id", "sku_id", "product_name",
            "spec_model", "unit", "english_name", "shelf", "dimensions_cm",
            "carton_size", "quantity_per_carton", "unit_weight_kg", "carton_weight_kg",
            "packaging_requirements", "location", "reference_cost", "source_id",
            "source_updated_at", "version", "created_at", "updated_at",
        )}
        return result


__all__ = [
    "WarehouseMasterService",
    "WarehouseMasterUpsert",
    "WarehouseProductService",
    "WarehouseProductUpsert",
]
