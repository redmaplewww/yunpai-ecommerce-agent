from __future__ import annotations

import csv
import io
from datetime import UTC, datetime
from types import SimpleNamespace

from ecommerce_agent.business.inventory import InventoryService
from ecommerce_agent.database import Database
from ecommerce_agent.readonly_data import ReportFileFormat, SourceKind
from ecommerce_agent.warehouse_import import (
    WarehouseImportService,
    WarehouseMappingDecision,
)


class _TableMappingModel:
    def __init__(self) -> None:
        self.settings = SimpleNamespace(
            model_enabled=False,
            model_mock_mode=True,
            model_provider="test",
            model_name="warehouse-mapping-fixture",
        )

    def generate_json(self, prompt, **kwargs):
        del prompt, kwargs
        return {
            "header_row": 1,
            "columns": [
                {"source_column_index": 0, "target_field": "sku_id", "confidence": 1},
                {"source_column_index": 1, "target_field": "product_name", "confidence": 1},
                {"source_column_index": 2, "target_field": "warehouse_id", "confidence": 1},
                {"source_column_index": 3, "target_field": "warehouse_name", "confidence": 1},
                {"source_column_index": 4, "target_field": "on_hand", "confidence": 1},
                {"source_column_index": 5, "target_field": "available_on_hand", "confidence": 1},
                {"source_column_index": 6, "target_field": "outbound_available", "confidence": 1},
                {"source_column_index": 7, "target_field": "unit", "confidence": 1},
            ],
            "notes": "fixture mapping",
        }


class _DisabledModel:
    def __init__(self) -> None:
        self.settings = SimpleNamespace(
            model_enabled=False,
            model_mock_mode=False,
            model_provider="test",
            model_name="disabled",
        )


def _csv_content() -> bytes:
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["库存查询表"])
    writer.writerow(
        [
            "商品编码", "商品名称", "仓库编码", "仓库名称", "即时库存（基本）",
            "可用库存（基本）", "可出库数量（基本）", "基本单位",
        ]
    )
    writer.writerow(["SKU-001", "测试商品", "CK-01", "主仓", "10", "8", "7", "件"])
    writer.writerow(["", "缺少编码", "CK-01", "主仓", "4", "4", "4", "件"])
    return output.getvalue().encode("utf-8")


def test_warehouse_schema_and_ai_import_join_product_and_warehouse(tmp_path) -> None:
    db = Database(tmp_path / "warehouse.sqlite3")
    db.initialize()
    with db.connect() as conn:
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        inventory_columns = {row[1] for row in conn.execute("PRAGMA table_info(inventory_balances)")}
    assert {"commerce_product_master", "commerce_warehouse_master"} <= tables
    assert {"available_on_hand", "outbound_available"} <= inventory_columns
    assert db.schema_version() == Database.SCHEMA_VERSION

    importer = WarehouseImportService(db, _TableMappingModel())
    content = _csv_content()
    preview = importer.preview(content, filename="库存.csv", file_format=ReportFileFormat.CSV)
    assert preview["header_row"] == 1
    assert {"sku_id", "product_name", "warehouse_id", "on_hand"} <= set(preview["mapped_fields"])
    assert preview["quality"]["valid_rows"] == 1
    assert preview["quality"]["rejected_rows"] == 1

    result = importer.import_table(
        "tenant-test",
        content,
        filename="库存.csv",
        file_format=ReportFileFormat.CSV,
        store_id="store-test",
        source_system="warehouse-fixture",
        source_kind=SourceKind.MANUAL,
        report_period="2026-08-21",
        data_as_of=datetime(2026, 8, 21, tzinfo=UTC),
    )
    assert result["status"] == "partial"
    assert result["inventory"]["domain_writes"]["applied"] == 1

    balances = InventoryService(db).list_balances("tenant-test", store_id="store-test")
    assert len(balances) == 1
    assert balances[0]["sku_id"] == "SKU-001"
    assert balances[0]["product_name"] == "测试商品"
    assert balances[0]["warehouse_name"] == "主仓"
    assert balances[0]["available_on_hand"] == "8"
    assert balances[0]["outbound_available"] == "7"


def test_warehouse_masters_only_does_not_duplicate_inventory(tmp_path) -> None:
    db = Database(tmp_path / "warehouse-masters-only.sqlite3")
    db.initialize()
    importer = WarehouseImportService(db, _TableMappingModel())
    result = importer.import_table(
        "tenant-test",
        _csv_content(),
        filename="库存.csv",
        file_format=ReportFileFormat.CSV,
        store_id="store-test",
        source_system="warehouse-fixture",
        source_kind=SourceKind.MANUAL,
        report_period="2026-08-21",
        data_as_of=datetime(2026, 8, 21, tzinfo=UTC),
        include_inventory=False,
    )
    assert result["inventory"] == {
        "status": "skipped",
        "replayed": False,
        "reason": "masters_only",
    }
    assert len(importer.products.list("tenant-test", store_id="store-test")) == 1
    assert len(importer.warehouses.list("tenant-test", store_id="store-test")) == 1
    assert InventoryService(db).list_balances("tenant-test", store_id="store-test") == []


def test_basic_alias_recognition_works_without_model(tmp_path) -> None:
    db = Database(tmp_path / "warehouse-basic.sqlite3")
    db.initialize()
    importer = WarehouseImportService(db, _DisabledModel())
    content = (
        "SKU,品名,仓库编号,仓库,库存量,可售库存,货位\n"
        "SKU-002,别名商品,WH-02,备用仓,12,10,A-01\n"
    ).encode("utf-8")

    preview = importer.preview(content, filename="aliases.csv", file_format=ReportFileFormat.CSV)
    assert preview["recognition_mode"] == "basic"
    assert {"sku_id", "product_name", "warehouse_id", "warehouse_name", "on_hand"} <= set(
        preview["mapped_fields"]
    )
    assert preview["quality"]["valid_rows"] == 1


def test_manual_mapping_can_add_nonstandard_headers(tmp_path) -> None:
    db = Database(tmp_path / "warehouse-manual.sqlite3")
    db.initialize()
    importer = WarehouseImportService(db, _DisabledModel())
    content = (
        "内部编码,展示名称,库号自定义,数量自定义\n"
        "SKU-003,手动商品,WH-03,6\n"
    ).encode("utf-8")
    manual = WarehouseMappingDecision.model_validate(
        {
            "header_row": 0,
            "columns": [
                {"source_column_index": 0, "target_field": "sku_id", "confidence": 1},
                {"source_column_index": 1, "target_field": "product_name", "confidence": 1},
                {"source_column_index": 2, "target_field": "warehouse_id", "confidence": 1},
                {"source_column_index": 3, "target_field": "on_hand", "confidence": 1},
            ],
            "notes": "现场人工确认列含义",
        }
    )
    preview = importer.preview(
        content,
        filename="manual.csv",
        file_format=ReportFileFormat.CSV,
        mapping=manual,
    )
    assert preview["recognition_mode"] == "manual"
    assert preview["quality"]["valid_rows"] == 1
    assert preview["mapped_fields"] == ["on_hand", "product_name", "sku_id", "warehouse_id"]
