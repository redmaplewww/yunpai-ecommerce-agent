from .catalog import CatalogItemUpsert, CatalogService
from .competitive import (
    CompetitiveAlertTransition,
    CompetitiveCustomDimension,
    CompetitiveEntityMatchCreate,
    CompetitiveIntelligenceService,
    CompetitiveMatchTransition,
    CompetitiveMonitorUpsert,
    CompetitiveProductIdentity,
    CompetitiveSignalCreate,
    CompetitorObservationCreate,
)
from .finance import (
    FinanceReportQuery,
    FinanceService,
    OperatingExpenseUpsert,
    ReconciliationTaskTransition,
    SettlementStatementUpsert,
)
from .inventory import InventoryBalanceUpsert, InventoryService
from .warehouse import (
    WarehouseMasterService,
    WarehouseMasterUpsert,
    WarehouseProductService,
    WarehouseProductUpsert,
)
from .marketing import (
    ContentDraftUpsert,
    MarketingDiagnosisQuery,
    MarketingPerformanceUpsert,
    MarketingService,
)
from .metrics import MetricQuery, MetricsService
from .ops_assistant import (
    CopywritingRegenerateRequest,
    CopywritingRequest,
    OpsAssistantService,
    OpsOperationRecordUpsert,
    OpsReportQuery,
)
from .orders import AfterSaleCaseType, OrderService, OrderUpsert

__all__ = [
    "CatalogItemUpsert",
    "CatalogService",
    "AfterSaleCaseType",
    "CompetitiveIntelligenceService",
    "CompetitiveAlertTransition",
    "CompetitiveCustomDimension",
    "CompetitiveEntityMatchCreate",
    "CompetitiveMatchTransition",
    "CompetitiveMonitorUpsert",
    "CompetitiveProductIdentity",
    "CompetitiveSignalCreate",
    "CompetitorObservationCreate",
    "ContentDraftUpsert",
    "CopywritingRegenerateRequest",
    "CopywritingRequest",
    "FinanceReportQuery",
    "FinanceService",
    "InventoryBalanceUpsert",
    "InventoryService",
    "WarehouseMasterService",
    "WarehouseMasterUpsert",
    "WarehouseProductService",
    "WarehouseProductUpsert",
    "MetricQuery",
    "MetricsService",
    "MarketingDiagnosisQuery",
    "MarketingPerformanceUpsert",
    "MarketingService",
    "OperatingExpenseUpsert",
    "OperationsService",
    "OpsAssistantService",
    "OpsOperationRecordUpsert",
    "OpsReportQuery",
    "OrderService",
    "OrderUpsert",
    "ReconciliationTaskTransition",
    "SettlementStatementUpsert",
]


def __getattr__(name: str):
    if name == "OperationsService":
        from .service import OperationsService

        return OperationsService
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
