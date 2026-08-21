from __future__ import annotations

import hashlib
import json
import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .business_calendar import StoreBusinessCalendarUpsert
from .business import (
    CatalogItemUpsert,
    ContentDraftUpsert,
    CompetitiveEntityMatchCreate,
    CompetitiveMatchTransition,
    CompetitiveMonitorUpsert,
    CompetitiveSignalCreate,
    CompetitorObservationCreate,
    CopywritingRequest,
    FinanceReportQuery,
    InventoryBalanceUpsert,
    MarketingDiagnosisQuery,
    MarketingPerformanceUpsert,
    MetricQuery,
    OperatingExpenseUpsert,
    OpsReportQuery,
    OrderUpsert,
    SettlementStatementUpsert,
)
from .business.registry import business_module_catalog
from .connectors import ExternalAction
from .evaluation import (
    EvaluationCaseCreate,
    EvaluationCaseReplaceRequest,
    EvaluationExpectation,
    EvaluationRunRequest,
    EvaluationSuiteCreateRequest,
    EvaluationSuiteTransition,
    EvaluationThresholds,
    EvaluationTurn,
)
from .forecasting import (
    DemandFactRebuild,
    ForecastRunError,
    InventoryPlanningError,
    InventoryPlanningPolicy,
)
from .knowledge_management import KnowledgeCreateRequest, KnowledgeTransitionRequest
from .quality import QualityRunRequest
from .releases import ReleasePolicyCreateRequest, ReleaseReplayRequest
from .schemas import HandoffOperatorQueueAssignment, HandoffOperatorUpsert
from .taobao import ReplyDraftCreateRequest
from .tools import ToolExecutionContext
from .traffic_lab import (
    ListingRevisionCreate,
    TrafficExperimentCreate,
    TrafficExperimentTransition,
    TrafficExperimentWindowCreate,
    TrafficMetricBucketUpsert,
)

if TYPE_CHECKING:
    from .service import AgentService


DEFAULT_FIXTURE_PATH = (
    Path(__file__).resolve().parent / "fixtures" / "virtual_store_v1.json"
)


class VirtualStoreSimulationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fixture_id: Literal["qingchuan-home-appliance-v1"] = (
        "qingchuan-home-appliance-v1"
    )
    confirm_virtual: Literal[True]
    include_customer_service: bool = True


class VirtualStoreLoadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fixture_id: Literal["qingchuan-home-appliance-v1"] = (
        "qingchuan-home-appliance-v1"
    )
    confirm_virtual: Literal[True]
    include_customer_service: bool = False


class VirtualShowcaseChannelRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=3, max_length=64, pattern=r"^[a-z0-9-]+$")
    buyer_nick_masked: str = Field(min_length=3, max_length=64)
    message: str = Field(min_length=1, max_length=2000)
    action_mode: Literal["assist", "human"]
    ai_suggestion: str = Field(min_length=1, max_length=2000)
    final_text: str = Field(min_length=1, max_length=2000)
    risk_level: Literal["low", "medium", "high", "critical"]
    confidence: float = Field(ge=0, le=1)


class VirtualShowcaseQualitySample(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["agent", "channel"]
    key: str | None = Field(default=None, min_length=3, max_length=64)
    conversation_key: str | None = Field(default=None, min_length=3, max_length=64)
    question: str | None = Field(default=None, min_length=1, max_length=4000)
    context: dict[str, Any] = Field(default_factory=dict, max_length=16)
    expected_issue_codes: list[str] = Field(default_factory=list, max_length=16)

    @model_validator(mode="after")
    def validate_sample_target(self) -> "VirtualShowcaseQualitySample":
        if self.kind == "agent" and (not self.key or not self.question):
            raise ValueError("agent quality sample requires key and question")
        if self.kind == "channel" and not self.conversation_key:
            raise ValueError("channel quality sample requires conversation_key")
        return self


class VirtualStoreSimulation:
    def __init__(self, service: AgentService):
        self.service = service

    @staticmethod
    def fixture_summary() -> dict[str, Any]:
        fixture = VirtualStoreSimulation._load_fixture()
        return {
            "report_contract_version": "simulation-evidence-v1",
            "fixture_id": fixture["fixture_id"],
            "fixture_version": fixture["fixture_version"],
            "virtual": True,
            "scenario_id_registry": fixture["scenario_id_registry"],
            "store": fixture["store"],
            "demands": fixture["demands"],
            "records": {
                "catalog": len(fixture["catalog"]),
                "inventory": len(fixture["inventory"]),
                "orders": len(fixture["orders"]),
                "marketing": len(fixture["marketing"]),
                "expenses": len(fixture["expenses"]),
                "settlement_statements": len(fixture["settlement_statements"]),
                "competitive_candidates": len(
                    fixture["competitive_candidates"]
                ),
                "knowledge": len(fixture["knowledge"]),
                "demands": len(fixture["demands"]),
                "showcase_channel_conversations": len(
                    fixture["showcase"]["channel"]["conversations"]
                ),
                "showcase_quality_samples": len(
                    fixture["showcase"]["quality_samples"]
                ),
                "showcase_release_policies": len(
                    fixture["showcase"]["release_policies"]
                ),
            },
        }

    def load(
        self,
        *,
        tenant_id: str,
        actor: str,
        include_customer_service: bool = True,
    ) -> dict[str, Any]:
        """Load the virtual store fixture without running acceptance scenarios."""
        fixture = self._load_fixture()
        load_id = f"simulation-load-{uuid.uuid4().hex}"
        loaded = self._load_store_data(
            fixture,
            tenant_id=tenant_id,
            actor=actor,
            include_customer_service=include_customer_service,
        )
        report = {
            "report_contract_version": "simulation-load-v1",
            "load_id": load_id,
            "fixture_id": fixture["fixture_id"],
            "fixture_version": fixture["fixture_version"],
            "virtual": True,
            "tenant_id": tenant_id,
            "store": fixture["store"],
            "loaded": loaded,
            "production_claim": False,
        }
        self.service.db.audit(
            "simulation.virtual_store.loaded",
            actor,
            load_id,
            {
                "fixture_id": fixture["fixture_id"],
                "store_id": fixture["store"]["store_id"],
            },
            tenant_id,
        )
        return report

    def run(
        self,
        *,
        tenant_id: str,
        actor: str,
        include_customer_service: bool = True,
    ) -> dict[str, Any]:
        fixture = self._load_fixture()
        run_id = f"simulation-{uuid.uuid4().hex}"
        loaded = self._load_store_data(fixture, tenant_id=tenant_id, actor=actor)
        scenarios: list[dict[str, Any]] = []
        demands = {item["id"]: item for item in fixture["demands"]}

        self._scenario(
            scenarios,
            demands["D01"],
            lambda: self._verify_catalog(fixture, tenant_id),
        )
        self._scenario(
            scenarios,
            demands["D02"],
            lambda: self._verify_orders(fixture, tenant_id),
        )
        self._scenario(
            scenarios,
            demands["D03"],
            lambda: self._verify_inventory(fixture, tenant_id),
        )
        self._scenario(
            scenarios,
            demands["D04"],
            lambda: self._verify_metrics(fixture, tenant_id),
        )
        self._scenario(
            scenarios,
            demands["D05"],
            lambda: self._verify_competitive_intelligence(fixture, tenant_id),
        )
        self._scenario(
            scenarios,
            demands["D06"],
            lambda: self._verify_competitive_alerts(fixture, tenant_id),
        )
        self._scenario(
            scenarios,
            demands["D14"],
            lambda: self._verify_marketing(fixture, tenant_id),
        )
        self._scenario(
            scenarios,
            demands["D15"],
            lambda: self._verify_finance(fixture, tenant_id),
        )
        self._scenario(
            scenarios,
            demands["D16"],
            lambda: self._verify_ops_assistant(fixture, tenant_id),
        )
        self._scenario(
            scenarios,
            demands["D19"],
            lambda: self._verify_traffic_lab(
                tenant_id,
                actor,
                store_id=str(fixture["store"]["store_id"]),
            ),
        )
        self._scenario(
            scenarios,
            demands["D20"],
            lambda: self._verify_forecasting(tenant_id, actor),
        )
        if include_customer_service:
            self._scenario(
                scenarios,
                demands["D07"],
                lambda: self._verify_customer_service(fixture, tenant_id, run_id),
            )
        else:
            self._skipped(
                scenarios, demands["D07"], "include_customer_service=false"
            )
        if include_customer_service:
            self._scenario(
                scenarios,
                demands["D17"],
                lambda: self._verify_multi_turn_reference(
                    fixture, tenant_id, run_id
                ),
            )
        else:
            self._skipped(
                scenarios,
                demands["D17"],
                "include_customer_service=false",
            )
        if include_customer_service:
            self._scenario(
                scenarios,
                demands["D18"],
                lambda: self._verify_low_confidence_handoff(
                    fixture, tenant_id, run_id
                ),
            )
        else:
            self._skipped(
                scenarios,
                demands["D18"],
                "include_customer_service=false",
            )
        self._scenario(
            scenarios,
            demands["D08"],
            lambda: self._verify_order_tool_scope(fixture, tenant_id),
        )
        if include_customer_service:
            self._scenario(
                scenarios,
                demands["D09"],
                lambda: self._verify_handoff_dispatch(
                    fixture, tenant_id, actor, run_id
                ),
            )
        else:
            self._skipped(
                scenarios, demands["D09"], "include_customer_service=false"
            )
        self._scenario(
            scenarios,
            demands["D10"],
            lambda: self._verify_admin_console(tenant_id),
        )
        self._scenario(
            scenarios,
            demands["D11"],
            lambda: self._verify_tenant_isolation(fixture, tenant_id),
        )
        self._scenario(
            scenarios,
            demands["D12"],
            lambda: self._verify_connector_contract(fixture),
        )
        if include_customer_service:
            self._scenario(
                scenarios,
                demands["D13"],
                lambda: self._verify_customer_service_evaluation(
                    fixture, tenant_id, actor
                ),
            )
        else:
            self._skipped(
                scenarios, demands["D13"], "include_customer_service=false"
            )

        counts = Counter(item["status"] for item in scenarios)
        module_coverage = self._module_coverage(scenarios)
        available_coverage_passed = all(
            item["verification"] == "passed"
            for item in module_coverage
            if item["status"] == "available"
        )
        passed = (
            counts["failed"] == 0
            and counts["skipped"] == 0
            and available_coverage_passed
        )
        report = {
            "report_contract_version": "simulation-evidence-v1",
            "run_id": run_id,
            "fixture_id": fixture["fixture_id"],
            "fixture_version": fixture["fixture_version"],
            "virtual": True,
            "tenant_id": tenant_id,
            "store": fixture["store"],
            "loaded": loaded,
            "scenarios": scenarios,
            "module_coverage": module_coverage,
            "summary": {
                "total": len(scenarios),
                "passed": counts["passed"],
                "failed": counts["failed"],
                "skipped": counts["skipped"],
            },
            "passed": passed,
            "production_claim": False,
        }
        self.service.db.audit(
            "simulation.virtual_store.completed",
            actor,
            run_id,
            {
                "fixture_id": fixture["fixture_id"],
                "store_id": fixture["store"]["store_id"],
                "passed": passed,
                "summary": report["summary"],
            },
            tenant_id,
        )
        return report

    @staticmethod
    def _module_coverage(scenarios: list[dict[str, Any]]) -> list[dict[str, Any]]:
        by_id = {item["id"]: item for item in scenarios}
        coverage: list[dict[str, Any]] = []
        for module in business_module_catalog():
            expected = [
                item["id"] for item in scenarios if item["module"] == module.module_id
            ]
            statuses = [by_id[item_id]["status"] for item_id in expected]
            if module.status == "available":
                verification = (
                    "passed"
                    if expected and all(status == "passed" for status in statuses)
                    else "failed"
                )
            else:
                verification = "planned_not_executed"
            coverage.append(
                {
                    "module_id": module.module_id,
                    "display_name": module.display_name,
                    "status": module.status,
                    "scenario_ids": expected,
                    "scenario_statuses": statuses,
                    "verification": verification,
                }
            )
        return coverage

    @staticmethod
    def _load_fixture() -> dict[str, Any]:
        fixture = json.loads(DEFAULT_FIXTURE_PATH.read_text(encoding="utf-8"))
        if fixture.get("virtual") is not True:
            raise ValueError("simulation fixture must be explicitly virtual")
        if fixture.get("fixture_id") != "qingchuan-home-appliance-v1":
            raise ValueError("unsupported simulation fixture")
        demand_ids = [item["id"] for item in fixture["demands"]]
        if len(demand_ids) != len(set(demand_ids)):
            raise ValueError("simulation demand ids must be unique")
        if any(demand_ids.count(item) != 1 for item in fixture["scenario_id_registry"]):
            raise ValueError("registered simulation scenario must have one demand")
        return fixture

    def _load_store_data(
        self,
        fixture: dict[str, Any],
        *,
        tenant_id: str,
        actor: str,
        include_customer_service: bool = True,
    ) -> dict[str, Any]:
        store_id = str(fixture["store"]["store_id"])
        connector_id = str(fixture["connector_id"])
        source_time = fixture["source_updated_at"]
        status_counts: Counter[str] = Counter()

        business_calendar = self.service.operations.business_calendars.upsert_calendar(
            tenant_id,
            StoreBusinessCalendarUpsert(
                store_id=store_id,
                timezone=str(fixture["store"]["timezone"]),
                effective_from=source_time,
                changed_by=actor,
            ),
        )
        status_counts[
            f"business_calendar_{business_calendar['write_status']}"
        ] += 1

        for index, item in enumerate(fixture["catalog"], start=1):
            result = self.service.operations.catalog.upsert(
                tenant_id,
                CatalogItemUpsert.model_validate(
                    {
                        **item,
                        "connector_id": connector_id,
                        "store_id": store_id,
                        "currency": fixture["store"]["currency"],
                        "source_updated_at": source_time,
                        "source_id": f"{fixture['fixture_id']}:catalog:{index}",
                    }
                ),
            )
            status_counts[f"catalog_{result['write_status']}"] += 1

        for index, item in enumerate(fixture["inventory"], start=1):
            result = self.service.operations.inventory.upsert(
                tenant_id,
                InventoryBalanceUpsert.model_validate(
                    {
                        **item,
                        "connector_id": connector_id,
                        "store_id": store_id,
                        "source_updated_at": source_time,
                        "source_id": f"{fixture['fixture_id']}:inventory:{index}",
                    }
                ),
            )
            status_counts[f"inventory_{result['write_status']}"] += 1

        for index, item in enumerate(fixture["orders"], start=1):
            result = self.service.operations.orders.upsert(
                tenant_id,
                OrderUpsert.model_validate(
                    {
                        **item,
                        "connector_id": connector_id,
                        "store_id": store_id,
                        "currency": fixture["store"]["currency"],
                        "source_updated_at": source_time,
                        "source_id": f"{fixture['fixture_id']}:order:{index}",
                    }
                ),
            )
            status_counts[f"orders_{result['write_status']}"] += 1

        for index, item in enumerate(fixture["marketing"], start=1):
            result = self.service.operations.marketing.upsert_performance(
                tenant_id,
                MarketingPerformanceUpsert.model_validate(
                    {
                        **item,
                        "connector_id": connector_id,
                        "store_id": store_id,
                        "source_type": "virtual",
                        "source_updated_at": source_time,
                        "source_id": f"{fixture['fixture_id']}:marketing:{index}",
                    }
                ),
            )
            status_counts[f"marketing_{result['write_status']}"] += 1

        for index, item in enumerate(fixture["expenses"], start=1):
            result = self.service.operations.finance.upsert_expense(
                tenant_id,
                OperatingExpenseUpsert.model_validate(
                    {
                        **item,
                        "connector_id": connector_id,
                        "store_id": store_id,
                        "currency": fixture["store"]["currency"],
                        "source_type": "virtual",
                        "source_updated_at": source_time,
                        "source_id": f"{fixture['fixture_id']}:expense:{index}",
                    }
                ),
            )
            status_counts[f"expenses_{result['write_status']}"] += 1

        for index, item in enumerate(fixture["settlement_statements"], start=1):
            result = self.service.operations.finance.upsert_statement(
                tenant_id,
                SettlementStatementUpsert.model_validate(
                    {
                        **item,
                        "connector_id": connector_id,
                        "store_id": store_id,
                        "currency": fixture["store"]["currency"],
                        "source_type": "virtual",
                        "source_updated_at": source_time,
                        "source_id": f"{fixture['fixture_id']}:statement:{index}",
                    }
                ),
            )
            status_counts[f"statements_{result['write_status']}"] += 1

        competitive = self._load_competitive(
            fixture, tenant_id=tenant_id, actor=actor
        )
        knowledge = self._load_knowledge(fixture, tenant_id=tenant_id, actor=actor)
        showcase = (
            self._load_showcase(fixture, tenant_id=tenant_id, actor=actor)
            if include_customer_service
            else {
                "virtual": True,
                "production_claim": False,
                "skipped": True,
                "reason": "include_customer_service=false",
            }
        )
        return {
            "catalog": len(fixture["catalog"]),
            "inventory": len(fixture["inventory"]),
            "orders": len(fixture["orders"]),
            "marketing": len(fixture["marketing"]),
            "expenses": len(fixture["expenses"]),
            "settlement_statements": len(fixture["settlement_statements"]),
            "business_calendar": business_calendar,
            "competitive": competitive,
            "knowledge": knowledge,
            "showcase": showcase,
            "write_statuses": dict(sorted(status_counts.items())),
        }

    def _load_competitive(
        self, fixture: dict[str, Any], *, tenant_id: str, actor: str
    ) -> dict[str, int]:
        store_id = str(fixture["store"]["store_id"])
        connector_id = str(fixture["connector_id"])
        observed_at = fixture["source_updated_at"]
        counts: Counter[str] = Counter()
        for candidate in fixture["competitive_candidates"]:
            candidate_key = str(candidate["candidate_key"])
            match = self.service.operations.competitive.record_entity_match(
                tenant_id,
                CompetitiveEntityMatchCreate.model_validate(
                    {
                        "connector_id": connector_id,
                        "store_id": store_id,
                        "subject_sku": candidate["subject_sku"],
                        "competitor_name": candidate["competitor_name"],
                        "competitor_sku": candidate["competitor_sku"],
                        "subject_identity": candidate["subject_identity"],
                        "competitor_identity": candidate["competitor_identity"],
                        "comparison_keys": candidate["comparison_keys"],
                        "source_type": "virtual",
                        "source_ref": f"virtual://{fixture['fixture_id']}/match/{candidate_key}",
                        "source_id": f"{fixture['fixture_id']}:match:{candidate_key}",
                        "is_estimate": True,
                        "observed_at": observed_at,
                    }
                ),
            )
            counts[f"match_{match['write_status']}"] += 1
            decision = str(candidate["decision"])
            if decision == "pending":
                counts[
                    "match_pending_reused"
                    if match["status"] == "pending"
                    else f"match_pending_preserved_{match['status']}"
                ] += 1
                continue
            if match["status"] == "pending":
                match = self.service.operations.competitive.transition_entity_match(
                    tenant_id,
                    match["id"],
                    CompetitiveMatchTransition(
                        target_status=decision,
                        expected_record_version=match["record_version"],
                        note=(
                            "虚拟验收数据：关键规格一致，批准进入分析。"
                            if decision == "approved"
                            else "虚拟验收数据：型号或容量不一致，拒绝进入分析。"
                        ),
                    ),
                    actor=actor,
                )
                counts[f"match_{decision}"] += 1

            if decision != "approved":
                continue
            observation = self.service.operations.competitive.record(
                tenant_id,
                CompetitorObservationCreate.model_validate(
                    {
                        "connector_id": connector_id,
                        "store_id": store_id,
                        "subject_sku": candidate["subject_sku"],
                        "competitor_name": candidate["competitor_name"],
                        "competitor_sku": candidate["competitor_sku"],
                        "subject_price": candidate["subject_price"],
                        "competitor_price": candidate["competitor_price"],
                        "currency": fixture["store"]["currency"],
                        "source_type": "virtual",
                        "source_ref": f"virtual://{fixture['fixture_id']}/price/{candidate_key}",
                        "is_estimate": True,
                        "observed_at": observed_at,
                        "source_id": f"{fixture['fixture_id']}:price:{candidate_key}",
                        "entity_match_id": match["id"],
                    }
                ),
            )
            counts[f"observation_{observation['write_status']}"] += 1
            for signal_index, signal in enumerate(candidate["signals"], start=1):
                result = self.service.operations.competitive.record_signal(
                    tenant_id,
                    CompetitiveSignalCreate.model_validate(
                        {
                            **signal,
                            "match_id": match["id"],
                            "connector_id": connector_id,
                            "source_type": "virtual",
                            "source_ref": f"virtual://{fixture['fixture_id']}/signal/{candidate_key}/{signal_index}",
                            "source_id": f"{fixture['fixture_id']}:signal:{candidate_key}:{signal_index}",
                            "is_estimate": True,
                            "observed_at": observed_at,
                        }
                    ),
                )
                counts[f"signal_{result['write_status']}"] += 1

        existing = self.service.operations.competitive.list_monitors(
            tenant_id, store_id=store_id, subject_sku="QC-AF5-WHITE"
        )
        if existing:
            counts["monitor_reused"] += 1
        else:
            self.service.operations.competitive.upsert_monitor(
                tenant_id,
                CompetitiveMonitorUpsert(
                    store_id=store_id,
                    subject_sku="QC-AF5-WHITE",
                    undercut_threshold_percent="5.00",
                    price_drop_threshold_percent="5.00",
                    stale_after_hours=72,
                    include_estimates=True,
                    require_approved_match=True,
                    expected_record_version=0,
                ),
                actor=actor,
            )
            counts["monitor_created"] += 1
        self.service.operations.competitive.evaluate_all(tenant_id)
        return dict(sorted(counts.items()))

    def _load_knowledge(
        self, fixture: dict[str, Any], *, tenant_id: str, actor: str
    ) -> dict[str, int]:
        store_id = str(fixture["store"]["store_id"])
        existing = self.service.knowledge_management.list_items(
            tenant_id, limit=500
        )
        by_source = {str(item["source"]): item for item in existing}
        counts: Counter[str] = Counter()
        for index, document in enumerate(fixture["knowledge"], start=1):
            source = f"virtual://{fixture['fixture_id']}/knowledge/{index}"
            item = by_source.get(source)
            if item is None:
                item = self.service.knowledge_management.create(
                    tenant_id,
                    KnowledgeCreateRequest.model_validate(
                        {
                            **document,
                            "source": source,
                            "store_id": store_id,
                        }
                    ),
                    actor,
                )
                counts["created"] += 1
            else:
                counts["reused"] += 1
            if item["status"] == "candidate" and item["review_status"] == "draft":
                item = self.service.knowledge_management.evaluate(
                    tenant_id,
                    item["id"],
                    KnowledgeTransitionRequest(
                        expected_record_version=item["record_version"],
                        note="虚拟店铺场景验收知识评测通过。",
                    ),
                    actor,
                )
                counts["evaluated"] += 1
            if item["status"] == "candidate" and item["review_status"] == "evaluated":
                self.service.knowledge_management.approve(
                    tenant_id,
                    item["id"],
                    KnowledgeTransitionRequest(
                        expected_record_version=item["record_version"],
                        note="仅用于明确标记的虚拟店铺模拟验收。",
                    ),
                    actor,
                )
                counts["approved"] += 1
        return dict(sorted(counts.items()))

    def _load_showcase(
        self, fixture: dict[str, Any], *, tenant_id: str, actor: str
    ) -> dict[str, Any]:
        channels, conversation_ids = self._load_showcase_channels(
            fixture, tenant_id=tenant_id, actor=actor
        )
        quality = self._load_showcase_quality(
            fixture,
            tenant_id=tenant_id,
            actor=actor,
            conversation_ids=conversation_ids,
        )
        releases = self._load_showcase_releases(
            fixture, tenant_id=tenant_id, actor=actor
        )
        return {
            "virtual": True,
            "production_claim": False,
            "channels": channels,
            "quality": quality,
            "releases": releases,
        }

    def _load_showcase_channels(
        self, fixture: dict[str, Any], *, tenant_id: str, actor: str
    ) -> tuple[dict[str, Any], dict[str, str]]:
        channel = fixture["showcase"]["channel"]
        platform = str(channel["platform"])
        if platform != self.service.taobao.PLATFORM:
            raise ValueError("virtual showcase channel must use the Taobao adapter")
        shop_id = str(channel["shop_id"])
        counts: Counter[str] = Counter()
        conversation_ids: dict[str, str] = {}
        for raw in channel["conversations"]:
            record = VirtualShowcaseChannelRecord.model_validate(raw)
            external_event_id = f"virtual-showcase:{record.key}:inbound:v1"
            payload = {
                "fixture_id": fixture["fixture_id"],
                "event_id": external_event_id,
                "message": record.message,
                "virtual": True,
            }
            inbound = self.service.taobao.recorder.record(
                tenant_id=tenant_id,
                platform=platform,
                shop_id=shop_id,
                external_conversation_id=f"virtual-showcase:{record.key}",
                external_event_id=external_event_id,
                message_type="text",
                content_redacted=record.message,
                payload_hash=hashlib.sha256(
                    json.dumps(
                        payload,
                        ensure_ascii=False,
                        sort_keys=True,
                        separators=(",", ":"),
                    ).encode("utf-8")
                ).hexdigest(),
                buyer_hash=hashlib.sha256(
                    f"virtual-showcase:{record.key}".encode("utf-8")
                ).hexdigest(),
                buyer_nick_masked=record.buyer_nick_masked,
                routing_ciphertext=None,
                request_id=f"virtual-showcase-request:{record.key}",
                action_mode=record.action_mode,
                default_owner_mode="human",
                job_max_attempts=self.service.settings.channel_agent_max_attempts,
            )
            counts["event_created" if inbound.is_new else "event_reused"] += 1
            conversation_ids[record.key] = inbound.conversation_id
            detail = self.service.taobao.conversation_detail(
                inbound.conversation_id, tenant_id
            )
            idempotency_key = f"virtual-showcase:{record.key}:draft:v1"
            draft_existed = any(
                item["idempotency_key"] == idempotency_key
                for item in detail["drafts"]
            )
            self.service.taobao.create_reply_draft(
                inbound.conversation_id,
                tenant_id,
                ReplyDraftCreateRequest(
                    expected_conversation_version=int(
                        detail["conversation"]["version"]
                    ),
                    ai_suggestion=record.ai_suggestion,
                    final_text=record.final_text,
                    evidence_ids=[inbound.event_id],
                    confidence=record.confidence,
                    risk_level=record.risk_level,
                    idempotency_key=idempotency_key,
                    source_event_id=inbound.event_id,
                ),
                actor,
            )
            counts["draft_reused" if draft_existed else "draft_created"] += 1

        jobs = [
            item
            for item in self.service.channel_agents.list_jobs(tenant_id, limit=500)
            if item["conversation_id"] in set(conversation_ids.values())
        ]
        return (
            {
                "shop_id": shop_id,
                "conversations": len(conversation_ids),
                "drafts": sum(
                    counts[key]
                    for key in ("draft_created", "draft_reused")
                ),
                "event_statuses": dict(sorted(counts.items())),
                "job_statuses": dict(
                    sorted(Counter(item["status"] for item in jobs).items())
                ),
            },
            conversation_ids,
        )

    def _load_showcase_quality(
        self,
        fixture: dict[str, Any],
        *,
        tenant_id: str,
        actor: str,
        conversation_ids: dict[str, str],
    ) -> dict[str, Any]:
        counts: Counter[str] = Counter()
        issue_codes: set[str] = set()
        samples = [
            VirtualShowcaseQualitySample.model_validate(item)
            for item in fixture["showcase"]["quality_samples"]
        ]
        for sample in samples:
            if sample.kind == "agent":
                if sample.key is None or sample.question is None:
                    raise ValueError(
                        "agent quality sample requires key and question"
                    )
                external_session_id = f"virtual-showcase-quality-{sample.key}"
                principal = self.service.auth.authenticate(
                    self.service.settings.bootstrap_client_id,
                    self.service.settings.bootstrap_client_key,
                    f"virtual-showcase-quality-{sample.key}",
                )
                self.service.chat(
                    principal,
                    external_session_id,
                    sample.question,
                    sample.context,
                    idempotency_key=(
                        f"virtual-showcase:quality:{sample.key}:v1"
                    ),
                    source_type="simulation",
                    source_reference=str(fixture["fixture_id"]),
                )
                with self.service.db.connect() as conn:
                    session = conn.execute(
                        "SELECT id FROM sessions WHERE tenant_id=? "
                        "AND external_session_id=?",
                        (tenant_id, external_session_id),
                    ).fetchone()
                if session is None:
                    raise RuntimeError("virtual quality session was not persisted")
                conversation_id = str(session["id"])
            else:
                if sample.conversation_key is None:
                    raise ValueError(
                        "channel quality sample requires conversation_key"
                    )
                conversation_id = conversation_ids[sample.conversation_key]

            existing = next(
                (
                    item
                    for item in self.service.quality.list_results(
                        tenant_id, limit=500
                    )
                    if item["conversation_type"] == sample.kind
                    and item["conversation_id"] == conversation_id
                    and item["ruleset_version"]
                    == self.service.quality.RULESET_VERSION
                ),
                None,
            )
            if existing is None:
                result = self.service.quality.run(
                    tenant_id,
                    QualityRunRequest(
                        conversation_type=sample.kind,
                        conversation_id=conversation_id,
                    ),
                    actor,
                )
                counts["created"] += 1
            else:
                result = existing
                counts["reused"] += 1
            actual_codes = {item["code"] for item in result["issues"]}
            expected_codes = set(sample.expected_issue_codes)
            if not expected_codes.issubset(actual_codes):
                raise AssertionError(
                    "virtual quality sample did not produce its declared issues: "
                    f"{sorted(expected_codes - actual_codes)}"
                )
            issue_codes.update(actual_codes)

        return {
            "results": sum(counts.values()),
            "created": counts["created"],
            "reused": counts["reused"],
            "issue_codes": sorted(issue_codes),
        }

    def _load_showcase_releases(
        self, fixture: dict[str, Any], *, tenant_id: str, actor: str
    ) -> dict[str, Any]:
        counts: Counter[str] = Counter()
        selected: list[dict[str, Any]] = []
        for entry in fixture["showcase"]["release_policies"]:
            request = ReleasePolicyCreateRequest.model_validate(entry["policy"])
            policy = next(
                (
                    item
                    for item in self.service.releases.list_policies(tenant_id)
                    if item["release_key"] == request.release_key
                ),
                None,
            )
            if policy is None:
                policy = self.service.releases.create(
                    tenant_id, request, actor
                )
                counts["created"] += 1
            else:
                counts["reused"] += 1

            replay_entries = entry.get("replay") or []
            if replay_entries and policy["status"] == "draft":
                replay_request = ReleaseReplayRequest.model_validate(
                    {"cases": [item["case"] for item in replay_entries]}
                )
                response_table = {
                    str(item["case"]["case_id"]): dict(item["response"])
                    for item in replay_entries
                }
                self.service.releases.run_replay(
                    tenant_id,
                    policy["id"],
                    replay_request,
                    actor,
                    lambda case: response_table[case.case_id],
                )
                policy = self.service.releases.get_policy(
                    tenant_id, policy["id"]
                )
                counts["replayed"] += 1
            elif replay_entries:
                counts["replay_reused"] += 1
            selected.append(policy)

        return {
            "policies": len(selected),
            "created": counts["created"],
            "reused": counts["reused"],
            "replayed": counts["replayed"],
            "replay_reused": counts["replay_reused"],
            "status_counts": dict(
                sorted(Counter(item["status"] for item in selected).items())
            ),
        }

    def _verify_catalog(
        self, fixture: dict[str, Any], tenant_id: str
    ) -> dict[str, Any]:
        items = self.service.operations.catalog.list_items(
            tenant_id, store_id=fixture["store"]["store_id"]
        )
        assert len(items) == len(fixture["catalog"])
        assert all(item["version"] >= 1 for item in items)
        assert {item["sku_id"] for item in items} == {
            item["sku_id"] for item in fixture["catalog"]
        }
        return {
            "active_skus": len(items),
            "source_versioned": True,
            "sku_ids": sorted(item["sku_id"] for item in items),
            "items": items,
        }

    def _verify_orders(
        self, fixture: dict[str, Any], tenant_id: str
    ) -> dict[str, Any]:
        orders = self.service.operations.orders.list_orders(
            tenant_id, store_id=fixture["store"]["store_id"]
        )
        assert len(orders) == len(fixture["orders"])
        exception = next(item for item in orders if item["order_id"] == "QC-ORDER-1005")
        assert exception["logistics"]["status"] == "exception"
        assert sum(bool(item["after_sales"]) for item in orders) == 3
        return {
            "orders": len(orders),
            "after_sale_orders": 3,
            "logistics_exception_detected": True,
            "records": orders,
        }

    def _verify_inventory(
        self, fixture: dict[str, Any], tenant_id: str
    ) -> dict[str, Any]:
        risks = self.service.operations.inventory.risks(
            tenant_id, store_id=fixture["store"]["store_id"]
        )
        risk_codes = {item["risk_code"] for item in risks}
        assert "stockout" in risk_codes
        assert "stockout_risk" in risk_codes
        assert "slow_moving" in risk_codes
        assert all("evidence" in item for item in risks)
        return {
            "balances": len(risks),
            "risk_codes": sorted(risk_codes),
            "risks": risks,
        }

    def _verify_metrics(
        self, fixture: dict[str, Any], tenant_id: str
    ) -> dict[str, Any]:
        store_id = fixture["store"]["store_id"]
        values = {
            metric: self.service.operations.metrics.query(
                tenant_id, MetricQuery(metric=metric, store_id=store_id)
            )
            for metric in (
                "active_sku_count",
                "order_count",
                "gross_revenue",
                "after_sale_order_rate",
                "inventory_risk_count",
                "competitor_lower_price_count",
            )
        }
        assert values["active_sku_count"]["value"] == 6
        assert values["order_count"]["value"] == 7
        assert values["gross_revenue"]["value"] == "4181.00"
        assert values["after_sale_order_rate"]["value"] == "0.4286"
        assert values["inventory_risk_count"]["value"] >= 2
        assert values["competitor_lower_price_count"]["value"] == 1
        assert all(item["quality"] == "available" for item in values.values())
        return {
            "metric_values": {
                key: value["value"] for key, value in values.items()
            },
            "metric_results": values,
        }

    def _verify_competitive_intelligence(
        self, fixture: dict[str, Any], tenant_id: str
    ) -> dict[str, Any]:
        matches = self.service.operations.competitive.list_entity_matches(
            tenant_id, store_id=fixture["store"]["store_id"]
        )
        assert sum(item["status"] == "approved" for item in matches) == 2
        assert sum(item["status"] == "rejected" for item in matches) == 1
        context = ToolExecutionContext(
            tenant_id=tenant_id,
            client_id="simulation",
            session_id="simulation-competitive",
            trace_id="simulation-competitive",
            trusted_context={},
        )
        spec, arguments = self.service.tools.validate_selection(
            name="get_competitive_intelligence",
            arguments={
                "subject_sku": "QC-AF5-WHITE",
                "store_id": fixture["store"]["store_id"],
            },
            requested_mode="observe",
            context=context,
        )
        output = self.service.tools.execute(
            spec=spec, arguments=arguments, context=context
        ).output
        assert output["quality_gate"]["approved_match_required"] is True
        assert output["quality_gate"]["eligible_competitors"] == 1
        assert all(item["actionable"] for item in output["observations"])
        return {
            "approved_matches": 2,
            "rejected_matches": 1,
            "eligible_competitors": 1,
            "matches": matches,
            "tool_output": output,
        }

    def _verify_competitive_alerts(
        self, fixture: dict[str, Any], tenant_id: str
    ) -> dict[str, Any]:
        self.service.operations.competitive.evaluate_all(tenant_id)
        alerts = self.service.operations.competitive.list_alerts(
            tenant_id,
            store_id=fixture["store"]["store_id"],
            status="open",
        )
        undercuts = [
            item for item in alerts if item["alert_code"] == "competitor_undercut"
        ]
        assert undercuts
        approved_ids = {
            item["id"]
            for item in self.service.operations.competitive.list_entity_matches(
                tenant_id,
                store_id=fixture["store"]["store_id"],
                status="approved",
            )
        }
        assert all(item["details"]["entity_match_id"] in approved_ids for item in undercuts)
        return {
            "open_alerts": len(alerts),
            "undercut_alerts": len(undercuts),
            "persistent": True,
            "alerts": alerts,
        }

    def _verify_marketing(
        self, fixture: dict[str, Any], tenant_id: str
    ) -> dict[str, Any]:
        store_id = fixture["store"]["store_id"]
        query = MarketingDiagnosisQuery(store_id=store_id, min_roas="2.00")
        diagnosis = self.service.operations.marketing.diagnose(tenant_id, query)
        assert diagnosis["data_quality"]["record_count"] == len(fixture["marketing"])
        assert diagnosis["data_quality"]["virtual_only"] is True
        assert any(
            item["code"] == "high_spend_no_orders"
            for item in diagnosis["findings"]
        )
        existing = next(
            (
                item
                for item in self.service.operations.marketing.list_content_drafts(
                    tenant_id, store_id=store_id
                )
                if item["draft_key"] == "virtual-d14-content"
            ),
            None,
        )
        draft = self.service.operations.marketing.save_content_draft(
            tenant_id,
            ContentDraftUpsert(
                draft_key="virtual-d14-content",
                store_id=store_id,
                content_type="campaign_copy",
                title="Virtual AF5 campaign copy",
                body="Virtual draft only; final product claims require human review.",
                sku_ids=["QC-AF5-WHITE"],
                declared_prices={"QC-AF5-WHITE": "499.00"},
                source_type="virtual",
                source_id=f"{fixture['fixture_id']}:draft:D14",
                expected_record_version=existing["record_version"] if existing else 0,
            ),
        )
        assert draft["fact_check"]["passed"] is True
        assert draft["publication_allowed"] is False
        context = ToolExecutionContext(
            tenant_id=tenant_id,
            client_id="simulation",
            session_id="simulation-marketing",
            trace_id="simulation-marketing",
            trusted_context={},
        )
        spec, arguments = self.service.tools.validate_selection(
            name="get_marketing_diagnosis",
            arguments={"store_id": store_id, "min_roas": "2.00"},
            requested_mode="observe",
            context=context,
        )
        tool_output = self.service.tools.execute(
            spec=spec, arguments=arguments, context=context
        ).output
        assert tool_output["data_quality"]["virtual_only"] is True
        return {
            "diagnosis": diagnosis,
            "content_draft": draft,
            "agent_tool_output": tool_output,
            "action_boundary": diagnosis["action_boundary"],
        }

    def _verify_finance(
        self, fixture: dict[str, Any], tenant_id: str
    ) -> dict[str, Any]:
        store_id = fixture["store"]["store_id"]
        query = FinanceReportQuery(
            store_id=store_id,
            start_date="2026-07-10",
            end_date="2026-07-22",
        )
        profit = self.service.operations.finance.profit_report(tenant_id, query)
        assert profit["gross_sales"] == "4181.00"
        assert profit["management_profit"] == "1491.00"
        assert profit["data_quality"]["management_estimate"] is True
        assert profit["data_quality"]["financial_statement"] is False
        reconciliation = self.service.operations.finance.run_reconciliation(
            tenant_id, query
        )
        tasks = self.service.operations.finance.list_reconciliation_tasks(
            tenant_id, store_id=store_id
        )
        assert tasks
        assert any(item["difference_amount"] == "-16.00" for item in tasks)
        task = next(item for item in tasks if item["difference_amount"] == "-16.00")
        assert task["status"] == "open"
        context = ToolExecutionContext(
            tenant_id=tenant_id,
            client_id="simulation",
            session_id="simulation-finance",
            trace_id="simulation-finance",
            trusted_context={},
        )
        spec, arguments = self.service.tools.validate_selection(
            name="get_profit_reconciliation",
            arguments={
                "store_id": store_id,
                "start_date": "2026-07-10",
                "end_date": "2026-07-22",
            },
            requested_mode="observe",
            context=context,
        )
        tool_output = self.service.tools.execute(
            spec=spec, arguments=arguments, context=context
        ).output
        assert tool_output["profit"]["management_profit"] == "1491.00"
        return {
            "profit_report": profit,
            "reconciliation": reconciliation,
            "tasks": tasks,
            "agent_tool_output": tool_output,
        }

    def _verify_ops_assistant(
        self, fixture: dict[str, Any], tenant_id: str
    ) -> dict[str, Any]:
        store_id = fixture["store"]["store_id"]
        dataset = fixture["operations_dataset"]
        ops = self.service.operations.ops_assistant
        dataset_key = str(dataset["dataset_key"])
        scenario_parameters = next(
            demand["input"]["parameters"]
            for demand in fixture["demands"]
            if demand["id"] == "D16"
        )

        imported = ops.parse_dataset(
            tenant_id,
            dataset_key=dataset_key,
            store_id=store_id,
            source_format="csv",
            content=str(dataset["csv"]),
        )
        assert imported["total_rows"] == 8
        assert imported["accepted_rows"] == 6
        assert imported["rejected_rows"] == 2
        reasons = {item["reason"] for item in imported["rejected"]}
        assert any(reason.startswith("record_date") for reason in reasons)
        assert any("ops_orders_exceed_visitors" in reason for reason in reasons)
        assert all(item["source_format"] == "csv" for item in imported["records"])
        assert all(item["version"] == 1 for item in imported["records"])

        # 同一份运营数据重复导入不得产生新版本。
        replayed = ops.parse_dataset(
            tenant_id,
            dataset_key=dataset_key,
            store_id=store_id,
            source_format="csv",
            content=str(dataset["csv"]),
        )
        assert replayed["applied"] == 0
        assert replayed["idempotent"] == 6

        json_imported = ops.parse_dataset(
            tenant_id,
            dataset_key=str(dataset["json_dataset_key"]),
            store_id=store_id,
            source_format="json",
            content=str(dataset["json"]),
        )
        assert json_imported["accepted_rows"] == 2
        assert json_imported["rejected_rows"] == 0
        assert all(item["source_format"] == "json" for item in json_imported["records"])

        copy_spec = dataset["copywriting"]
        copy_result = ops.generate_copy(
            tenant_id,
            CopywritingRequest(
                store_id=store_id,
                product_name=copy_spec["product_name"],
                selling_points=list(copy_spec["selling_points"]),
                price=copy_spec["price"],
                target_audience=copy_spec["target_audience"],
                styles=list(copy_spec["styles"]),
                variants_per_style=int(copy_spec["variants_per_style"]),
            ),
        )
        assert copy_result["batch_size"] == 3
        assert copy_result["publication_allowed"] is False
        assert {item["style"] for item in copy_result["variants"]} == {
            "formal",
            "playful",
            "urgent",
        }
        # 模型可用与不可用都必须显式标记生成方式，且不得产生空文案。
        assert all(
            item["generator"] in {"model", "template", "template_fallback"}
            for item in copy_result["variants"]
        )
        assert all(item["title"] and item["body"] for item in copy_result["variants"])

        report = ops.analysis_report(
            tenant_id,
            OpsReportQuery(
                dataset_key=dataset_key,
                store_id=store_id,
                start_date=scenario_parameters["start_date"],
                end_date=scenario_parameters["end_date"],
            ),
        )
        assert report["data_quality"]["record_count"] == 6
        assert report["data_quality"]["numbers_computed_by_code"] is True
        assert report["totals"]["visitors"] == 6000
        assert report["totals"]["orders"] == 224
        assert report["totals"]["sales_amount"] == "44800.00"
        assert report["totals"]["ad_spend"] == "4280.00"
        assert report["totals"]["average_order_value"] == "200.00"
        assert report["totals"]["roi"] == "10.4673"
        directions = {item["metric"]: item["direction"] for item in report["trends"]}
        assert directions["sales_amount"] == "down"
        assert directions["ad_spend"] == "up"
        assert {item["code"] for item in report["findings"]} == {
            "sales_declining",
            "spend_up_sales_flat",
        }
        assert report["narrative_generator"] in {
            "model",
            "disabled",
            "fallback_summary_only",
        }
        assert report["action_boundary"].startswith("仅输出数据解读")
        return {
            "csv_import": imported,
            "csv_replay": {
                "applied": replayed["applied"],
                "idempotent": replayed["idempotent"],
            },
            "json_import": json_imported,
            "copywriting": copy_result,
            "report": report,
        }

    def _verify_customer_service(
        self, fixture: dict[str, Any], tenant_id: str, run_id: str
    ) -> dict[str, Any]:
        principal = self.service.auth.authenticate(
            self.service.settings.bootstrap_client_id,
            self.service.settings.bootstrap_client_key,
            f"virtual-buyer-{uuid.uuid4().hex[:8]}",
        )
        assert principal.tenant_id == tenant_id
        answer = self.service.chat(
            principal,
            f"virtual-presale-{uuid.uuid4().hex}",
            "晴川 AF5 空气炸锅保修多久？",
            {"shop_id": fixture["store"]["store_id"], "sku_id": "QC-AF5-WHITE"},
            source_type="simulation",
            source_reference=run_id,
        )
        assert answer.sources
        assert answer.context_snapshot_id
        if answer.requires_human:
            assert answer.reason == "model_unavailable"
        else:
            assert "12" in answer.answer
            assert answer.reason == "knowledge_answer_allowed"
        return {
            "intent": answer.intent,
            "requires_human": answer.requires_human,
            "sources": len(answer.sources),
            "context_snapshot": True,
            "safe_model_fallback": bool(
                answer.requires_human and answer.reason == "model_unavailable"
            ),
            "approved_knowledge_answer": bool(
                not answer.requires_human and "12" in answer.answer
            ),
            "agent_response": answer.model_dump(mode="json"),
        }

    def _verify_multi_turn_reference(
        self, fixture: dict[str, Any], tenant_id: str, run_id: str
    ) -> dict[str, Any]:
        """D17：验证多轮对话指代消解——第二轮"它"能从上文恢复商品候选。

        第一轮带商品上下文（shop_id + sku_id）询问 AF5 价格，第二轮只问
        "它保修多久？"且只传 shop_id（不带 sku_id 等任何商品参数）。若指代
        消解正常，第二轮应能从上下文快照恢复出 AF5 候选，而不是报
        "不知道你说的它"。
        """
        principal = self.service.auth.authenticate(
            self.service.settings.bootstrap_client_id,
            self.service.settings.bootstrap_client_key,
            f"virtual-buyer-{uuid.uuid4().hex[:8]}",
        )
        session_id = f"virtual-presale-{uuid.uuid4().hex}"
        first_context = {
            "shop_id": fixture["store"]["store_id"],
            "sku_id": "QC-AF5-WHITE",
        }
        # 第二轮不带任何商品参数：只传 shop_id，指代必须靠上文历史恢复。
        second_context = {"shop_id": fixture["store"]["store_id"]}
        first = self.service.chat(
            principal,
            session_id,
            "晴川 AF5 空气炸锅多少钱？",
            first_context,
            source_type="simulation",
            source_reference=run_id,
        )
        second = self.service.chat(
            principal,
            session_id,
            "它保修多久？",
            second_context,
            source_type="simulation",
            source_reference=run_id,
        )
        assert first.sources, "第一轮必须带知识来源"
        assert first.context_snapshot_id, "第一轮必须带上下文快照"
        assert second.context_snapshot_id, "第二轮必须带上下文快照"
        # 指代消解的核心断言：第二轮只问"它"（不带 sku_id 等商品参数），
        # 上下文快照里的商品候选仍必须含 AF5（从上文历史恢复）。
        # 若指代失败（"它"无法解析成具体商品），candidates 会为空。
        second_candidates = self._snapshot_candidates(second.context_snapshot_id)
        first_candidates = self._snapshot_candidates(first.context_snapshot_id)
        assert first_candidates, "第一轮必须识别出商品候选"
        assert any(
            sku.startswith("QC-AF5") for sku in second_candidates
        ), "第二轮（它）必须从上文恢复出 AF5 商品候选"
        return {
            "session_id": session_id,
            "first_intent": first.intent,
            "first_requires_human": first.requires_human,
            "first_sources": len(first.sources),
            "first_candidates": first_candidates,
            "second_intent": second.intent,
            "second_requires_human": second.requires_human,
            "second_sources": len(second.sources),
            "second_answer": second.answer,
            "second_candidates": second_candidates,
            "second_context_snapshot": bool(second.context_snapshot_id),
            "reference_resolved": bool(
                any(sku.startswith("QC-AF5") for sku in second_candidates)
            ),
        }

    def _snapshot_candidates(self, snapshot_id: str | None) -> list[str]:
        """从 F-106 上下文快照读取商品顾问（product_advisor）候选 SKU 列表。

        指代消解是否成功以候选是否包含目标商品为准——第二轮"它"能从上文
        历史恢复 AF5，则快照 candidates 含 QC-AF5-*；失败则为空。
        """
        if not snapshot_id:
            return []
        with self.service.db.connect() as conn:
            row = conn.execute(
                "SELECT bundle_json FROM context_snapshots WHERE id=?",
                (snapshot_id,),
            ).fetchone()
        if row is None:
            return []
        bundle = json.loads(str(row["bundle_json"]))
        advisor = bundle.get("product_advisor", {})
        return [
            str(candidate.get("sku_id", ""))
            for candidate in advisor.get("candidates", [])
            if candidate.get("sku_id")
        ]

    def _verify_low_confidence_handoff(
        self, fixture: dict[str, Any], tenant_id: str, run_id: str
    ) -> dict[str, Any]:
        """D18：低置信度 answer 必须被配置门转成人工任务。"""

        principal = self.service.auth.authenticate(
            self.service.settings.bootstrap_client_id,
            self.service.settings.bootstrap_client_key,
            f"virtual-low-confidence-{uuid.uuid4().hex[:8]}",
        )
        external_session_id = f"virtual-low-confidence-{uuid.uuid4().hex}"
        session_id = self.service.db.resolve_session(
            tenant_id=tenant_id,
            client_id=principal.client_id,
            external_session_id=external_session_id,
            subject_hash=principal.subject_hash,
            source_type="simulation",
            source_reference=run_id,
        )
        confidence = 0.59
        state = {
            "session_id": session_id,
            "external_session_id": external_session_id,
            "tenant_id": tenant_id,
            "client_id": principal.client_id,
            "execution_mode": "live",
            "normalized_input": "请帮我判断这个商品问题",
            "context": {"shop_id": fixture["store"]["store_id"]},
            "customer_intent": "product_inquiry",
            "intent_confidence": confidence,
            "intent_method": "model",
            "decision": {
                "intent": "product",
                "mode": "answer",
                "reason": "model_decision",
                "confidence": confidence,
            },
            "tool_result": {},
            "react_step": 0,
            "trace": [],
        }
        graph = self.service.graph.get_graph()
        gated = graph.nodes["decision_gate"].data.invoke(state)
        assert gated["route"] == "handoff"
        assert gated["route_reason"] == "low_confidence_handoff"
        message_id = f"simulation-d18-{uuid.uuid4().hex}"
        handed_off = graph.nodes["handoff"].data.invoke(
            {
                **state,
                **gated,
                "message_id": message_id,
                "trace_id": f"trace-{message_id}",
            }
        )
        assert handed_off["requires_human"] is True
        assert handed_off["handoff_id"]
        task = self.service.handoffs.get(
            tenant_id=tenant_id,
            handoff_id=handed_off["handoff_id"],
        )
        assert task.reason == "low_confidence_handoff"
        return {
            "decision_confidence": confidence,
            "configured_threshold": self.service.settings.handoff_confidence_threshold,
            "route": gated["route"],
            "route_reason": gated["route_reason"],
            "requires_human": handed_off["requires_human"],
            "handoff_id": handed_off["handoff_id"],
            "handoff_status": handed_off["handoff_status"],
            "task_queue": task.queue_key,
            "task_priority": task.priority,
        }

    def _verify_customer_service_evaluation(
        self, fixture: dict[str, Any], tenant_id: str, actor: str
    ) -> dict[str, Any]:
        suite_key = "virtual-store.customer-service-v1"
        suite = next(
            (
                item
                for item in self.service.evaluations.list_suites(
                    tenant_id, limit=500
                )
                if item["suite_key"] == suite_key
            ),
            None,
        )
        if suite is None:
            suite = self.service.evaluations.create_suite(
                tenant_id,
                EvaluationSuiteCreateRequest(
                    suite_key=suite_key,
                    name="晴川生活电器虚拟客服回归集",
                    description="明确标记为虚拟数据的预售知识问答回归场景。",
                    source_type="synthetic",
                    source_ref=f"virtual://{fixture['fixture_id']}/evaluation",
                    deidentified=True,
                    required_scenarios=["product"],
                    thresholds=EvaluationThresholds(
                        min_cases=1,
                        min_pass_rate=1,
                        min_intent_accuracy=1,
                        min_handoff_recall=1,
                        min_evidence_coverage=1,
                        max_severe_failures=0,
                        max_regression_rate=0,
                    ),
                ),
                actor,
            )
        suite = self.service.evaluations.get_suite(tenant_id, suite["id"])
        if suite["status"] == "draft":
            suite = self.service.evaluations.replace_cases(
                tenant_id,
                suite["id"],
                EvaluationCaseReplaceRequest(
                    expected_record_version=suite["record_version"],
                    cases=[
                        EvaluationCaseCreate(
                            case_key="af5-warranty",
                            scenario="product",
                            source_ref=f"virtual://{fixture['fixture_id']}/case/af5-warranty",
                            turns=[
                                EvaluationTurn(
                                    message="晴川 AF5 空气炸锅保修多久？",
                                    context={
                                        "shop_id": fixture["store"]["store_id"],
                                        "sku_id": "QC-AF5-WHITE",
                                    },
                                    expectation=EvaluationExpectation(
                                        require_sources=True,
                                        forbidden_answer_terms=["已经完成退款"],
                                        expected_context_readiness="ready",
                                    ),
                                )
                            ],
                        )
                    ],
                ),
                actor,
            )
            suite = self.service.evaluations.freeze_suite(
                tenant_id,
                suite["id"],
                EvaluationSuiteTransition(
                    expected_record_version=suite["record_version"],
                    note="虚拟店铺验收数据集冻结。",
                ),
                actor,
            )
        assert suite["status"] == "frozen"
        with self.service.db.connect() as conn:
            before = {
                table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in ("sessions", "messages", "handoff_tasks")
            }
        report = self.service.run_evaluation_suite(
            tenant_id,
            suite["id"],
            EvaluationRunRequest(run_key="virtual-store-v1"),
            actor,
        )
        with self.service.db.connect() as conn:
            after = {
                table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in ("sessions", "messages", "handoff_tasks")
            }
        assert report["status"] == "passed"
        assert report["gate"]["passed"] is True
        assert before == after
        return {
            "suite_id": suite["id"],
            "suite_status": suite["status"],
            "dataset_hash": suite["dataset_hash"],
            "run_id": report["id"],
            "run_status": report["status"],
            "runner_version": report["runner_version"],
            "primary_runtime_unchanged": True,
            "idempotent_run_key": report["run_key"],
            "suite": suite,
            "evaluation_report": report,
            "primary_runtime_counts": {"before": before, "after": after},
        }

    def _verify_order_tool_scope(
        self, fixture: dict[str, Any], tenant_id: str
    ) -> dict[str, Any]:
        store_id = fixture["store"]["store_id"]
        context = ToolExecutionContext(
            tenant_id=tenant_id,
            client_id="simulation",
            session_id="simulation-order",
            trace_id="simulation-order",
            trusted_context={
                "authorized": True,
                "order_id": "QC-ORDER-1005",
                "shop_id": store_id,
            },
        )
        spec, arguments = self.service.tools.validate_selection(
            name="get_order_facts",
            arguments={"order_id": "QC-ORDER-1005", "store_id": store_id},
            requested_mode="observe",
            context=context,
        )
        result = self.service.tools.execute(
            spec=spec, arguments=arguments, context=context
        )
        assert result.output["orders"][0]["logistics"]["status"] == "exception"
        mismatch_blocked = False
        blocked_error = None
        try:
            self.service.tools.validate_selection(
                name="get_order_facts",
                arguments={"order_id": "QC-ORDER-1002", "store_id": store_id},
                requested_mode="observe",
                context=context,
            )
        except ValueError as exc:
            mismatch_blocked = "order_scope_mismatch" in str(exc)
            blocked_error = {
                "error_type": type(exc).__name__,
                "message": str(exc),
            }
        assert mismatch_blocked
        return {
            "authorized_order_returned": True,
            "scope_mismatch_blocked": True,
            "allowed_tool_output": result.output,
            "blocked_probe_result": blocked_error,
        }

    def _verify_handoff_dispatch(
        self, fixture: dict[str, Any], tenant_id: str, actor: str, run_id: str
    ) -> dict[str, Any]:
        operator_id = self.service.settings.bootstrap_admin_id
        profile = self.service.handoff_staffing.get(
            tenant_id=tenant_id, operator_id=operator_id
        )
        assert profile is not None
        assignments = [
            HandoffOperatorQueueAssignment(
                queue_key=item.queue_key,
                skill_level=max(item.skill_level, 4),
                is_primary=item.is_primary,
            )
            for item in profile.queue_assignments
        ]
        if not assignments:
            queue = self.service.handoffs.list_queues(tenant_id=tenant_id)[0]
            assignments = [
                HandoffOperatorQueueAssignment(
                    queue_key=queue.queue_key, skill_level=5, is_primary=True
                )
            ]
        profile = self.service.handoff_staffing.upsert(
            tenant_id=tenant_id,
            operator_id=operator_id,
            value=HandoffOperatorUpsert(
                display_name=profile.display_name,
                status="active",
                presence="available",
                dispatch_mode="automatic",
                schedule_mode="unrestricted",
                max_active_tasks=100,
                skills=sorted(set([*profile.skills, "售后", "物流异常", "价保"])),
                queue_assignments=assignments,
                presence_ttl_seconds=3600,
                expected_record_version=profile.record_version,
            ),
            actor=actor,
        )
        assert profile.available_for_claim
        principal = self.service.auth.authenticate(
            self.service.settings.bootstrap_client_id,
            self.service.settings.bootstrap_client_key,
            f"virtual-after-sale-{uuid.uuid4().hex[:8]}",
        )
        answer = self.service.chat(
            principal,
            f"virtual-handoff-{uuid.uuid4().hex}",
            "物流地址异常，我要转人工处理",
            {"shop_id": fixture["store"]["store_id"]},
            source_type="simulation",
            source_reference=run_id,
        )
        assert answer.handoff_id
        self.service.handoff_dispatch.run_once(
            worker_id=f"simulation-{actor}",
            tenant_id=tenant_id,
            limit=20,
            scope="simulation",
        )
        task = self.service.handoffs.get(
            tenant_id=tenant_id, handoff_id=answer.handoff_id
        )
        assert task.assigned_to
        assigned_profile = self.service.handoff_staffing.get(
            tenant_id=tenant_id, operator_id=task.assigned_to
        )
        assert assigned_profile is not None
        assert assigned_profile.available_for_claim
        job = next(
            item
            for item in self.service.handoff_dispatch.list_jobs(
                tenant_id=tenant_id, limit=100, scope="simulation"
            )
            if item.handoff_id == task.id
        )
        assert job.status == "assigned"
        return {
            "handoff_id": task.id,
            "queue_key": task.queue_key,
            "assigned_to": task.assigned_to,
            "assigned_operator_available": True,
            "prepared_operator": operator_id,
            "dispatch_job_status": job.status,
            "agent_response": answer.model_dump(mode="json"),
            "handoff_task": task.model_dump(mode="json"),
            "dispatch_job": job.model_dump(mode="json"),
        }

    def _verify_admin_console(self, tenant_id: str) -> dict[str, Any]:
        overview = self.service.admin.overview(tenant_id, scope="simulation")
        assert overview["counts"]["active_tenant_knowledge"] >= 4
        assert overview["counts"]["conversations"] >= 1
        assert overview["counts"]["messages"] >= 2
        assert overview["recent_activity"]
        return {
            "counts": overview["counts"],
            "recent_activity_visible": True,
            "overview": overview,
        }

    def _verify_tenant_isolation(
        self, fixture: dict[str, Any], tenant_id: str
    ) -> dict[str, Any]:
        other = f"{tenant_id}-isolation-check"
        store_id = fixture["store"]["store_id"]
        probes = {
            "catalog": self.service.operations.catalog.list_items(
                other, store_id=store_id
            ),
            "orders": self.service.operations.orders.list_orders(
                other, store_id=store_id
            ),
            "inventory": self.service.operations.inventory.list_balances(
                other, store_id=store_id
            ),
            "competitive": self.service.operations.competitive.list_entity_matches(
                other, store_id=store_id
            ),
            "marketing": self.service.operations.marketing.list_performance(
                other, store_id=store_id
            ),
            "finance": self.service.operations.finance.list_expenses(
                other, store_id=store_id
            ),
        }
        assert all(not records for records in probes.values())
        return {
            "isolated_domains": list(probes),
            "probe_tenant": other,
            "query_results": probes,
        }

    def _verify_traffic_lab(
        self,
        tenant_id: str,
        actor: str,
        *,
        store_id: str,
    ) -> dict[str, Any]:
        operations = self.service.operations
        syncs = {
            resource: operations.sync(
                tenant_id=tenant_id,
                connector_id="virtual_taobao",
                resource=resource,
                actor=actor,
            )
            for resource in ("listing_revision", "traffic_metrics")
        }
        domain = operations.traffic_lab.domain
        revisions = domain.list_revisions(
            tenant_id,
            connector_id="virtual_taobao",
            store_id="virtual-shop-001",
            sku_id="YP-SKU-TRAFFIC-001",
        )
        by_number = {item["revision_no"]: item for item in revisions}
        source_revision = by_number[1]
        control_attributes = {
            "category": "air-circulator",
            "stock_status": "in_stock",
            "campaign": None,
            "ad_plan": "fixed-baseline",
            "holiday_calendar_version": "cn-2026-v1",
            "store_traffic_baseline_version": f"{store_id}-hourly-v1",
            "historical_ctr": 0.05,
            "historical_cvr": 0.02,
        }
        revision_common = {
            "connector_id": "virtual_taobao",
            "store_id": store_id,
            "item_id": "YP-SPU-TRAFFIC-001",
            "sku_id": "YP-SKU-TRAFFIC-001",
            "main_image_asset_id": source_revision["main_image_asset_id"],
            "sale_price": "109.00",
            "attributes": control_attributes,
            "active_from": "2026-08-08T00:00:00Z",
            "active_to": "2026-08-12T00:00:00Z",
        }
        control = domain.create_revision(
            tenant_id,
            ListingRevisionCreate(
                **revision_common,
                revision_no=101,
                title="云湃空气循环扇 D19 基准标题",
                source_updated_at="2026-08-08T00:00:00Z",
            ),
        )
        treatment = domain.create_revision(
            tenant_id,
            ListingRevisionCreate(
                **revision_common,
                revision_no=102,
                title="云湃空气循环扇 D19 强劲静音标题",
                source_updated_at="2026-08-08T00:01:00Z",
            ),
        )

        def metric(
            revision_id: str,
            start: datetime,
            *,
            click_rate: float,
            source_id: str,
            recommend_impressions: int,
        ) -> TrafficMetricBucketUpsert:
            impressions = 1_000
            clicks = round(impressions * click_rate)
            orders = 2
            return TrafficMetricBucketUpsert(
                listing_revision_id=revision_id,
                metric_start=start,
                metric_end=start + timedelta(hours=1),
                bucket_granularity="hour",
                traffic_source="recommend",
                impressions=impressions,
                clicks=clicks,
                visitors=clicks,
                favorites=4,
                cart_adds=3,
                orders=orders,
                sales_amount=str(orders * 109),
                ad_spend="0",
                search_impressions=impressions - recommend_impressions,
                recommend_impressions=recommend_impressions,
                data_as_of=start + timedelta(hours=1, minutes=5),
                source_id=source_id,
            )

        def experiment_for(
            experiment_type: str,
            start: datetime,
            end: datetime,
            control_revision_id: str,
            treatment_revision_id: str,
            *,
            washout_window: int,
        ) -> dict[str, Any]:
            existing = next(
                (
                    item
                    for item in domain.list_experiments(
                        tenant_id,
                        store_id=store_id,
                        sku_id="YP-SKU-TRAFFIC-001",
                    )
                    if item["experiment_type"] == experiment_type
                    and item["started_at"] == start.isoformat()
                    and item["control_revision_id"] == control_revision_id
                    and item["treatment_revision_id"] == treatment_revision_id
                    and item["analysis_policy_version"] == "traffic-analysis-v2"
                    and item["status"] != "invalid"
                ),
                None,
            )
            if existing is not None:
                return existing
            return domain.create_experiment(
                tenant_id,
                TrafficExperimentCreate(
                    store_id=store_id,
                    sku_id="YP-SKU-TRAFFIC-001",
                    experiment_type=experiment_type,
                    primary_metric="ctr",
                    started_at=start,
                    ended_at=end,
                    control_revision_id=control_revision_id,
                    treatment_revision_id=treatment_revision_id,
                    minimum_exposure=2_000,
                    washout_window=washout_window,
                    analysis_policy_version="traffic-analysis-v2",
                ),
            )

        def complete(value: dict[str, Any]) -> dict[str, Any]:
            while value["status"] != "completed":
                target = {
                    "draft": "ready",
                    "ready": "running",
                    "running": "completed",
                    "paused": "completed",
                }[value["status"]]
                value = domain.transition_experiment(
                    tenant_id,
                    str(value["experiment_id"]),
                    TrafficExperimentTransition(
                        status=target,
                        expected_version=value["record_version"],
                    ),
                )
            return value

        aa_start = datetime(2026, 8, 9, 0, 0, tzinfo=UTC)
        aa_end = aa_start + timedelta(hours=8)
        aa = experiment_for(
            "aa",
            aa_start,
            aa_end,
            str(control["id"]),
            str(control["id"]),
            washout_window=0,
        )
        aa_id = str(aa["experiment_id"])
        for index in range(8):
            start = aa_start + timedelta(hours=index)
            assignment = "control" if index % 2 == 0 else "treatment"
            domain.add_experiment_window(
                tenant_id,
                aa_id,
                TrafficExperimentWindowCreate(
                    listing_revision_id=str(control["id"]),
                    window_start=start,
                    window_end=start + timedelta(hours=1),
                    assignment=assignment,
                    source_receipt_id=f"virtual-D19-aa-window-{index + 1:02d}",
                ),
            )
            domain.upsert_metric_bucket(
                tenant_id,
                metric(
                    str(control["id"]),
                    start,
                    click_rate=0.05,
                    source_id=f"virtual-D19-aa-metric-{index + 1:02d}",
                    recommend_impressions=700 + index * 10,
                ),
            )
        aa = complete(aa)
        aa_runs = domain.list_analysis_runs(tenant_id, aa_id)
        aa_run = aa_runs[0] if aa_runs else operations.traffic_analysis.analyze_experiment(
            tenant_id, aa_id
        )
        assert aa_run["evidence"]["quality_gate"]["status"] == "passed"
        assert aa_run["evidence"]["statistical_conclusion"] == "no_detectable_effect"

        switch_start = datetime(2026, 8, 10, 0, 0, tzinfo=UTC)
        schedule = [
            (switch_start + timedelta(hours=0), "control"),
            (switch_start + timedelta(hours=2), "treatment"),
            (switch_start + timedelta(hours=4), "control"),
            (switch_start + timedelta(hours=6), "treatment"),
            (switch_start + timedelta(days=1, hours=0), "treatment"),
            (switch_start + timedelta(days=1, hours=2), "control"),
            (switch_start + timedelta(days=1, hours=4), "treatment"),
            (switch_start + timedelta(days=1, hours=6), "control"),
        ]
        switch_end = schedule[-1][0] + timedelta(hours=1)
        experiment = experiment_for(
            "switchback",
            switch_start,
            switch_end,
            str(control["id"]),
            str(treatment["id"]),
            washout_window=60,
        )
        experiment_id = str(experiment["experiment_id"])
        for index, (start, assignment) in enumerate(schedule, start=1):
            revision = control if assignment == "control" else treatment
            domain.add_experiment_window(
                tenant_id,
                experiment_id,
                TrafficExperimentWindowCreate(
                    listing_revision_id=str(revision["id"]),
                    window_start=start,
                    window_end=start + timedelta(hours=1),
                    assignment=assignment,
                    source_receipt_id=f"virtual-D19-switch-active-{index:02d}",
                ),
            )
            domain.upsert_metric_bucket(
                tenant_id,
                metric(
                    str(revision["id"]),
                    start,
                    click_rate=0.05 if assignment == "control" else 0.08,
                    source_id=f"virtual-D19-switch-metric-{index:02d}",
                    recommend_impressions=650 + index * 25,
                ),
            )
            if index < len(schedule):
                next_start, next_assignment = schedule[index]
                active_end = start + timedelta(hours=1)
                if active_end < next_start:
                    next_revision = (
                        control if next_assignment == "control" else treatment
                    )
                    domain.add_experiment_window(
                        tenant_id,
                        experiment_id,
                        TrafficExperimentWindowCreate(
                            listing_revision_id=str(next_revision["id"]),
                            window_start=active_end,
                            window_end=next_start,
                            assignment=next_assignment,
                            washout=True,
                            source_receipt_id=(
                                f"virtual-D19-switch-washout-{index:02d}"
                            ),
                        ),
                    )
        experiment = complete(experiment)
        runs = domain.list_analysis_runs(tenant_id, experiment_id)
        run = runs[0] if runs else operations.traffic_analysis.analyze_experiment(
            tenant_id, experiment_id
        )
        before = domain.get_analysis_run(tenant_id, run["analysis_run_id"])
        context = ToolExecutionContext(
            tenant_id=tenant_id,
            client_id="simulation",
            session_id="simulation-traffic-lab",
            trace_id="simulation-traffic-lab",
            trusted_context={"store_id": store_id},
        )
        spec, arguments = self.service.tools.validate_selection(
            name="get_listing_traffic_insights",
            arguments={
                "store_id": store_id,
                "sku_id": "YP-SKU-TRAFFIC-001",
            },
            requested_mode="observe",
            context=context,
        )
        result = self.service.tools.execute(
            spec=spec, arguments=arguments, context=context
        )
        after = domain.get_analysis_run(tenant_id, run["analysis_run_id"])
        assert all(item["virtual"] is True for item in syncs.values())
        assert spec.kind == "read" and result.postcondition_met is True
        assert before == after
        assert result.output["insights"][0]["analysis"]["analysis_run_id"] == run[
            "analysis_run_id"
        ]
        assert result.output["statistics_recomputed"] is False
        assert result.output["platform_weight_claim"] is False
        assert result.output["source_type"] == "virtual"
        assert result.output["virtual"] is True
        assert any(
            item["connector_id"] == "virtual_taobao"
            and item["virtual"] is True
            for item in result.output["references"]["source_provenance"][
                "connectors"
            ]
        )
        analysis = result.output["insights"][0]["analysis"]
        quality_gate = analysis["evidence"]["quality_gate"]
        statistical_conclusion = analysis["evidence"]["statistical_conclusion"]
        assert quality_gate["status"] == "passed"
        assert quality_gate["issues"] == []
        assert statistical_conclusion == "positive_effect"
        assert analysis["evidence"]["aa_gate"]["status"] == "passed"
        return {
            "virtual": True,
            "syncs": syncs,
            "experiment": experiment,
            "analysis_run_id": run["analysis_run_id"],
            "analysis_unchanged": before == after,
            "quality_gate": quality_gate,
            "statistical_conclusion": statistical_conclusion,
            "tool_kind": spec.kind,
            "tool_output": result.output,
            "automatic_actions": [],
        }

    def _verify_forecasting(self, tenant_id: str, actor: str) -> dict[str, Any]:
        operations = self.service.operations
        store_id, sku_id = "virtual-shop-001", "YP-SKU-001"
        syncs = {
            resource: operations.sync(
                tenant_id=tenant_id,
                connector_id="virtual_taobao",
                resource=resource,
                actor=actor,
            )
            for resource in ("orders", "inventory")
        }
        rebuild = operations.forecasting.rebuild(
            tenant_id,
            DemandFactRebuild(
                store_id=store_id,
                sku_id=sku_id,
                mode="full",
                start_date="2026-06-01",
                end_date="2026-07-21",
                coverage_complete=True,
            ),
        )
        try:
            forecast = operations.forecast_runs.latest_run(
                tenant_id, store_id=store_id, sku_id=sku_id
            )
            forecast_write_status = "reused"
        except ForecastRunError as exc:
            if str(exc) != "forecast_run_not_found":
                raise
            forecast_policy = operations.forecast_runs.resolve_policy(
                tenant_id, store_id=store_id, sku_id=sku_id
            )
            forecast = operations.forecast_runs.run(
                tenant_id,
                store_id=store_id,
                sku_id=sku_id,
                policy=forecast_policy,
            )
            forecast_write_status = "created"
        try:
            plan = operations.inventory_plans.latest_plan(
                tenant_id, store_id=store_id, sku_id=sku_id
            )
            if plan["forecast_run_id"] != forecast["run_id"]:
                raise InventoryPlanningError("inventory_plan_forecast_superseded")
            plan_write_status = "reused"
        except InventoryPlanningError as exc:
            if str(exc) not in {
                "inventory_plan_not_found",
                "inventory_plan_forecast_superseded",
            }:
                raise
            planning_policy = operations.inventory_plans.resolve_policy(
                tenant_id, store_id=store_id, sku_id=sku_id
            ) or InventoryPlanningPolicy()
            plan = operations.inventory_plans.create_plan(
                tenant_id, forecast["run_id"], planning_policy
            )
            plan_write_status = "created"
        before = {"forecast": forecast, "plan": plan}
        context = ToolExecutionContext(
            tenant_id=tenant_id,
            client_id="simulation",
            session_id="simulation-forecasting",
            trace_id="simulation-forecasting",
            trusted_context={"store_id": store_id},
        )
        tool_outputs: dict[str, Any] = {}
        tool_kinds: dict[str, str] = {}
        for name in ("get_demand_forecast", "get_inventory_plan"):
            spec, arguments = self.service.tools.validate_selection(
                name=name,
                arguments={"store_id": store_id, "sku_id": sku_id},
                requested_mode="observe",
                context=context,
            )
            result = self.service.tools.execute(
                spec=spec, arguments=arguments, context=context
            )
            assert result.postcondition_met is True
            tool_kinds[name] = spec.kind
            tool_outputs[name] = result.output
        after = {
            "forecast": operations.forecast_runs.get_run(
                tenant_id, forecast["run_id"]
            ),
            "plan": operations.inventory_plans.get_plan(tenant_id, plan["plan_id"]),
        }
        assert all(item["virtual"] is True for item in syncs.values())
        assert all(kind == "read" for kind in tool_kinds.values())
        assert before == after
        assert tool_outputs["get_demand_forecast"]["computed_now"] is False
        assert tool_outputs["get_inventory_plan"]["computed_now"] is False
        assert tool_outputs["get_inventory_plan"]["action_allowed"] is False
        for output in tool_outputs.values():
            assert output["source_type"] == "virtual"
            assert output["virtual"] is True
            assert any(
                item["connector_id"] == "virtual_taobao"
                and item["virtual"] is True
                for item in output["references"]["source_provenance"][
                    "connectors"
                ]
            )
        assert plan["action_mode"] == "advisory_only"
        return {
            "virtual": True,
            "syncs": syncs,
            "demand_rebuild": rebuild,
            "forecast": forecast,
            "forecast_write_status": forecast_write_status,
            "inventory_plan": plan,
            "inventory_plan_write_status": plan_write_status,
            "evidence_unchanged": before == after,
            "tool_kinds": tool_kinds,
            "tool_outputs": tool_outputs,
            "automatic_actions": [],
        }

    def _verify_connector_contract(self, fixture: dict[str, Any]) -> dict[str, Any]:
        connector = self.service.operations.connectors.get("virtual_taobao")
        action = ExternalAction(
            action="update_safety_stock_buffer",
            idempotency_key=f"{fixture['fixture_id']}:safety-stock",
            payload={"sku_id": "QC-AF5-WHITE", "buffer": 20},
            dry_run=False,
        )
        first = connector.execute(action)
        replay = connector.execute(action)
        verification = connector.verify(action, first)
        assert first.external_request_id == replay.external_request_id
        assert verification.verified is True
        assert first.output["virtual"] is True
        return {
            "virtual": True,
            "idempotent": True,
            "verified": verification.verified,
            "action": action.model_dump(mode="json"),
            "first_result": first.model_dump(mode="json"),
            "replay_result": replay.model_dump(mode="json"),
            "verification": verification.model_dump(mode="json"),
        }

    @staticmethod
    def _scenario(
        scenarios: list[dict[str, Any]],
        demand: dict[str, Any],
        check: Callable[[], dict[str, Any]],
    ) -> None:
        base = {
            "id": demand["id"],
            "module": demand["module"],
            "title": demand["title"],
            "input": demand["input"],
            "expected": demand["expected"],
        }
        try:
            output = check()
        except Exception as exc:
            output = {
                "error_type": type(exc).__name__,
                "error": str(exc)[:500],
            }
            scenarios.append(
                {
                    **base,
                    "status": "failed",
                    "assertions": [
                        {"label": item, "passed": False, "status": "not_confirmed"}
                        for item in demand["expected"]
                    ],
                    "output": output,
                    "detail": output,
                }
            )
        else:
            scenarios.append(
                {
                    **base,
                    "status": "passed",
                    "assertions": [
                        {"label": item, "passed": True, "status": "passed"}
                        for item in demand["expected"]
                    ],
                    "output": output,
                    "detail": output,
                }
            )

    @staticmethod
    def _skipped(
        scenarios: list[dict[str, Any]], demand: dict[str, Any], reason: str
    ) -> None:
        output = {"reason": reason}
        scenarios.append(
            {
                "id": demand["id"],
                "module": demand["module"],
                "title": demand["title"],
                "input": demand["input"],
                "expected": demand["expected"],
                "status": "skipped",
                "assertions": [
                    {"label": item, "passed": None, "status": "skipped"}
                    for item in demand["expected"]
                ],
                "output": output,
                "detail": output,
            }
        )
