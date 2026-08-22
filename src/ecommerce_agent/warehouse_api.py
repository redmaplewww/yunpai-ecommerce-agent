from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Callable

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from .auth import AdminPrincipal
from .llm import ModelError
from .readonly_data import ReportFileFormat, SourceKind
from .service import AgentService
from .warehouse_import import WarehouseMappingDecision


def _parse_mapping_json(value: str | None) -> WarehouseMappingDecision | None:
    if not value:
        return None
    try:
        return WarehouseMappingDecision.model_validate(json.loads(value))
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError("warehouse_manual_mapping_invalid") from exc


def build_warehouse_router(
    service: AgentService,
    require_admin: Callable[..., AdminPrincipal],
) -> APIRouter:
    router = APIRouter(prefix="/v1/warehouse", tags=["warehouse"])

    @router.post("/imports/preview")
    async def preview_warehouse_import(
        request: Request,
        filename: str = Query(default="warehouse-table", min_length=1, max_length=256),
        file_format: ReportFileFormat = Query(default=ReportFileFormat.XLSX),
        sheet_name: str | None = Query(default=None, max_length=128),
        mapping_json: str | None = Query(default=None, max_length=30000),
        admin: AdminPrincipal = Depends(require_admin),
    ) -> dict[str, object]:
        del admin
        try:
            mapping = _parse_mapping_json(mapping_json)
            return service.warehouse_importer.preview(
                await request.body(),
                filename=filename,
                file_format=file_format,
                sheet_name=sheet_name,
                mapping=mapping,
            )
        except ModelError as exc:
            raise HTTPException(status_code=503, detail="warehouse_ai_unavailable") from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/imports")
    async def import_warehouse_table(
        request: Request,
        store_id: str = Query(..., min_length=1, max_length=128),
        filename: str = Query(default="warehouse-table", min_length=1, max_length=256),
        file_format: ReportFileFormat = Query(default=ReportFileFormat.XLSX),
        sheet_name: str | None = Query(default=None, max_length=128),
        source_system: str = Query(
            default="warehouse_ai_import", min_length=1, max_length=128,
            pattern=r"^[A-Za-z0-9_.:/-]+$",
        ),
        source_kind: SourceKind = Query(default=SourceKind.MANUAL),
        report_period: str = Query(default="current", min_length=1, max_length=256),
        data_as_of: datetime | None = Query(default=None),
        include_inventory: bool = Query(default=True),
        mapping_json: str | None = Query(default=None, max_length=30000),
        admin: AdminPrincipal = Depends(require_admin),
    ) -> dict[str, object]:
        effective_data_as_of = data_as_of or datetime.now(UTC)
        try:
            mapping = _parse_mapping_json(mapping_json)
            result = service.warehouse_importer.import_table(
                admin.tenant_id,
                await request.body(),
                filename=filename,
                file_format=file_format,
                store_id=store_id,
                source_system=source_system,
                source_kind=source_kind,
                report_period=report_period,
                data_as_of=effective_data_as_of,
                sheet_name=sheet_name,
                include_inventory=include_inventory,
                mapping=mapping,
            )
        except ModelError as exc:
            raise HTTPException(status_code=503, detail="warehouse_ai_unavailable") from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        inventory = result.get("inventory") or {}
        audit_target = str((inventory.get("manifest") or {}).get("import_id", "masters-only"))
        service.db.audit(
            "warehouse.imported",
            admin.admin_id,
            audit_target,
            {
                "store_id": store_id,
                "source_system": source_system,
                "status": result["status"],
                "replayed": result["replayed"],
                "mapping_version": result["recognition"]["mapping_version"],  # type: ignore[index]
                "prompt_version": result["recognition"]["prompt_version"],  # type: ignore[index]
            },
            admin.tenant_id,
        )
        return result

    @router.get("/products")
    def list_warehouse_products(
        store_id: str | None = Query(default=None, max_length=128),
        sku_id: str | None = Query(default=None, max_length=128),
        limit: int = Query(default=100, ge=1, le=500),
        admin: AdminPrincipal = Depends(require_admin),
    ) -> list[dict[str, object]]:
        return service.warehouse_importer.products.list(
            admin.tenant_id, store_id=store_id, sku_id=sku_id, limit=limit
        )

    @router.get("/warehouses")
    def list_warehouse_masters(
        store_id: str | None = Query(default=None, max_length=128),
        warehouse_id: str | None = Query(default=None, max_length=128),
        limit: int = Query(default=100, ge=1, le=500),
        admin: AdminPrincipal = Depends(require_admin),
    ) -> list[dict[str, object]]:
        return service.warehouse_importer.warehouses.list(
            admin.tenant_id,
            store_id=store_id,
            warehouse_id=warehouse_id,
            limit=limit,
        )

    return router


__all__ = ["build_warehouse_router"]
