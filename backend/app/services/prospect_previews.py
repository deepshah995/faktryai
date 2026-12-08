"""Stateless + DB-backed interactive Ops Audit Preview builder for food manufacturing prospects."""

from __future__ import annotations

import json
import logging
import re
from urllib.parse import urlparse

from backend.app.db.models.preview import ProspectPreview
from backend.app.schemas.preview import (
    ProspectAgentPlan,
    ProspectPreviewCreate,
    ProspectPreviewFinding,
    ProspectPreviewResponse,
)
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

DEFAULT_SIMULATION_NOTICE = (
    "Interactive Simulation Mode: Scenarios and dollar figures below are illustrative "
    "food-manufacturing benchmarks (not verified plant metrics). Your 14-day audit uses "
    "read-only CSV/Google Sheets exports from your own ERP, inventory, or QA logs."
)

DEFAULT_PILOT_PLAN: list[dict[str, str]] = [
    {
        "phase": "Days 1–3 · Read-Only Sidecar Connect",
        "detail": (
            "Drop 2 weeks of read-only ingredient POs, supplier invoices, receiving/shrinkage logs, "
            "or batch-production CSVs (or Google Sheets) into Faktry AI — zero ERP code changes or write permissions."
        ),
    },
    {
        "phase": "Days 4–9 · Swarm Rule Calibration",
        "detail": (
            "RecipeGuard, CostSentry, LinePulse & SafeBatch cross-check ingredient price creep, "
            "receiving shortfalls, recipe yield loss, allergen changeover schedules, and HACCP/CFIA traceability gaps."
        ),
    },
    {
        "phase": "Days 10–14 · Verified ROI Briefing",
        "detail": (
            "Review verified caught dollars ($) and reclaimed QA/operations hours in a side-by-side "
            "approval queue and PlantBeacon executive Google Doc before deciding on rollout."
        ),
    },
]

_SYSTEM_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("Fishbowl", (r"\bfishbowl\b",)),
    ("NetSuite", (r"\bnetsuite\b",)),
    ("QuickBooks", (r"\bquickbooks\b", r"\bqbo\b")),
    ("SAP Business One", (r"\bsap\s+business\s+one\b", r"\bsap\s+b1\b", r"\bsap\b")),
    ("Sage", (r"\bsage\b",)),
    ("Infor Food & Beverage", (r"\binfor\b",)),
    ("EDI", (r"\bedi\b", r"\bsps\s+commerce\b")),
    (
        "Barcode & Lot Traceability",
        (r"\bbarcod\w*", r"\blot[\s-]trace\w*", r"\btraceability\b", r"\brfid\b"),
    ),
    (
        "Excel & Batch Spreadsheets",
        (r"\bexcel\b", r"\bspreadsheets?\b", r"\bgoogle\s+sheets?\b", r"\bcsv\b", r"\berp\b", r"\bmrp\b"),
    ),
]

_COMPLIANCE_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("SQF", (r"\bsqf\b", r"\bsafe\s+quality\s+food\b")),
    ("BRCGS", (r"\bbrcgs\b", r"\bbrc\b")),
    ("HACCP", (r"\bhaccp\b",)),
    (
        "CFIA SFCR",
        (r"\bcfia\b", r"\bsfcr\b", r"\bcfa\s+sfcr\b", r"\bsafe\s+food\s+for\s+canadians\b"),
    ),
    ("ISO 22000", (r"\biso\s*22000\b", r"\bfssc\s*22000\b")),
    ("Organic", (r"\borganic\b",)),
    ("Halal", (r"\bhalal\b",)),
    ("Kosher", (r"\bkosher\b",)),
    ("Gluten-Free", (r"\bgluten[\s-]free\b", r"\bgfco\b")),
    ("Peanut-Free Facility", (r"\bpeanut[\s-]free\b", r"\bnut[\s-]free\b")),
]


def _matches_any(lower_text: str, patterns: tuple[str, ...]) -> bool:
    return any(re.search(pattern, lower_text) for pattern in patterns)


def normalize_preview_slug(raw_value: str) -> str:
    """Normalize a domain, URL, or slug into a safe lowercase URL slug."""
    raw = (raw_value or "").strip().lower()
    if not raw:
        return "custom-plant"
    if "://" in raw or "." in raw:
        candidate = raw if "://" in raw else f"https://{raw}"
        parsed = urlparse(candidate)
        host = (parsed.hostname or "").strip().lower().removeprefix("www.")
        for tld in (".com", ".ca", ".net", ".org", ".io", ".us", ".co", ".biz"):
            if host.endswith(tld):
                host = host[: -len(tld)]
                break
        if host:
            raw = host
    slug = re.sub(r"[^a-z0-9-]+", "-", raw).strip("-")
    if slug.endswith(("-com", "-net", "-org")):
        slug = slug[:-4]
    elif slug.endswith(("-ca", "-io", "-us")):
        slug = slug[:-3]
    return (slug[:80] or "custom-plant").strip("-")


def detect_erp_and_compliance(text_corpus: str) -> tuple[list[str], list[str]]:
    """Extract observed ERP/inventory software and food-safety standards from signal text."""
    lower = (text_corpus or "").lower()
    systems = [label for label, patterns in _SYSTEM_PATTERNS if _matches_any(lower, patterns)]
    if not systems:
        systems = ["Existing Bakery / Plant ERP", "Production & Receiving Spreadsheets"]
    certs = [label for label, patterns in _COMPLIANCE_PATTERNS if _matches_any(lower, patterns)]
    return systems[:5], certs[:5]


_SEEDED_RAW: dict[str, dict] = {
    "niche-bakeries": {
        "slug": "niche-bakeries",
        "domain": "niche-bakeries.ca",
        "company_name": "Niche Bakeries Corp.",
        "subsector": "Wholesale & Commercial Bakery (Cafes & Grocers)",
        "location": "Toronto / GTA, ON",
        "erp_stack": [
            "Accounting / ERP (QuickBooks, Sage, or NetSuite — to verify)",
            "Excel Batch & Recipe Spreadsheets",
            "Receiving Dock & Wholesale Order Logs",
        ],
        "compliance_tags": ["CFIA SFCR", "HACCP", "Allergen Control (to verify)"],
        "executive_hook": (
            "Illustrative wholesale-bakery sidecar preview: catch flour, butter & egg price creep, "
            "receiving shortfalls, recipe yield loss, and CFIA recall-packet gaps using read-only exports."
        ),
        "observed_signals": [
            "Toronto / GTA wholesale and commercial bakery supplying cafes and grocers (to verify on discovery)",
            "High-turnover flour, butter, egg, dairy, and packaging purchasing across multi-SKU daily bake schedules (to verify on discovery)",
            "Typical bakery workflows bridge accounting/ERP exports, Excel production sheets, and manual lot/allergen binders (to verify on discovery)",
        ],
        "top_opportunities": [
            "Catch flour, butter, cream & egg supplier price creep plus unbilled cafe/grocer rush drops before AP/AR close (CostSentry)",
            "Reconcile dock ingredient weights vs. POs and detect dough/batter recipe yield loss early (RecipeGuard)",
            "Guard allergen-aware mixer and oven changeover sequences across nut, dairy, egg & gluten runs (LinePulse)",
            "Compile 1-click HACCP / CFIA SFCR lot-traceability packets and weekly PlantBeacon ROI briefs (SafeBatch & PlantBeacon)",
        ],
        "agent_deployments": [
            {
                "agent_id": "bom_guard",
                "agent_name": "RecipeGuard",
                "code_name": "BG-01",
                "focus": "Ingredient Receiving Shortfalls & Recipe Yield Loss",
                "workflow_hook": "Cross-check dock receiving weights against vendor POs and compare batch dough/batter output vs. standard recipe yields.",
                "est_hours_saved_month": 28.0,
            },
            {
                "agent_id": "cost_sentry",
                "agent_name": "CostSentry",
                "code_name": "CS-02",
                "focus": "Flour, Butter & Egg Price Creep + Wholesale Billing Audit",
                "workflow_hook": "Audit supplier invoices against contracted ingredient price tiers and catch unbilled cafe/grocer rush deliveries.",
                "est_hours_saved_month": 26.0,
            },
            {
                "agent_id": "line_pulse",
                "agent_name": "LinePulse",
                "code_name": "LP-03",
                "focus": "Oven Schedule Sync & Allergen-Aware Changeover Guardrails",
                "workflow_hook": "Keep mixer, proofer, and oven runs synced across shifts and flag high-risk allergen washdown conflicts.",
                "est_hours_saved_month": 22.0,
            },
            {
                "agent_id": "quality_shield",
                "agent_name": "SafeBatch",
                "code_name": "QS-04",
                "focus": "HACCP / CFIA SFCR Lot-Traceability & Recall-Readiness Packets",
                "workflow_hook": "Link incoming ingredient lot codes, supplier COAs, and bake-batch sheets into instant CFIA mock-recall binders.",
                "est_hours_saved_month": 24.0,
            },
            {
                "agent_id": "plant_beacon",
                "agent_name": "PlantBeacon",
                "code_name": "PB-05",
                "focus": "Weekly Bakery Margin Recovery & Ops ROI Briefing",
                "workflow_hook": "Roll up ingredient cost savings, batch yield trends, and reclaimed QA hours into a weekly Google Docs & Sheets brief.",
                "est_hours_saved_month": 14.0,
            },
        ],
        "simulated_findings": [
            {
                "issue_title": "Illustrative: Unsalted Butter & Liquid Egg Invoice Billed Above Contracted Tier Rate",
                "agent_name": "CostSentry",
                "exception_type": "rate_mismatch",
                "estimated_monthly_impact_usd": 2640.0,
                "reclaimed_hours_month": 14.0,
                "source_systems": ["Ingredient Blanket PO Sheet", "Supplier AP Invoice Export"],
                "summary": "Illustrative bakery benchmark: catches unapproved dairy and egg unit-price creep before weekly AP release.",
            },
            {
                "issue_title": "Illustrative: Bulk Bread Flour Short-Received vs. Scale Slip + Dough Yield Variance",
                "agent_name": "RecipeGuard",
                "exception_type": "quantity_mismatch",
                "estimated_monthly_impact_usd": 2180.0,
                "reclaimed_hours_month": 16.0,
                "source_systems": ["Dock Receiving Scale CSV", "Excel Batch Yield Sheet"],
                "summary": "Illustrative bakery benchmark: flags short-weighed flour sacks at dock receiving and highlights elevated lamination trim loss.",
            },
            {
                "issue_title": "Illustrative: Allergen Washdown Gap Flagged Between Almond Pastry & Nut-Free Cafe Loaf Run",
                "agent_name": "LinePulse",
                "exception_type": "dispatch_discrepancy",
                "estimated_monthly_impact_usd": 1850.0,
                "reclaimed_hours_month": 12.0,
                "source_systems": ["Bakery Bake Schedule", "Sanitation Changeover Log"],
                "summary": "Illustrative bakery benchmark: flags schedule swaps when a tree-nut batch precedes a nut-free SKU without sanitation sign-off.",
            },
            {
                "issue_title": "Illustrative: Missing Ingredient COA Link Holding CFIA SFCR Mock-Recall Packet",
                "agent_name": "SafeBatch",
                "exception_type": "quantity_mismatch",
                "estimated_monthly_impact_usd": 1420.0,
                "reclaimed_hours_month": 18.0,
                "source_systems": ["Supplier Lot COA Archive", "Wholesale Pallet Delivery Log"],
                "summary": "Illustrative bakery benchmark: pre-builds backward/forward lot trace across flour, dairy, and wholesale cafe deliveries.",
            },
        ],
        "est_monthly_savings_usd": 8090.0,
        "est_monthly_hours_saved": 114.0,
    },
    "humbervalleyfoods": {
        "slug": "humbervalleyfoods",
        "domain": "humbervalleyfoods.ca",
        "company_name": "Humber Valley Frozen Dough & Bakery Co. (Illustrative)",
        "subsector": "Commercial Frozen Dough, Par-Baked Breads & Foodservice Pastry",
        "location": "Mississauga, ON (GTA)",
        "erp_stack": ["Fishbowl", "QuickBooks", "EDI", "Barcode & Lot Traceability"],
        "compliance_tags": ["SQF", "HACCP", "CFIA SFCR", "Kosher"],
        "executive_hook": (
            "Connect Fishbowl, QuickBooks, and grocery EDI exports through a read-only sidecar to stop "
            "dough yield shrink, cold-chain receiving shortfalls, and SQF audit scrambling."
        ),
        "observed_signals": [
            "Illustrative GTA commercial frozen-dough plant supplying regional grocers and QSR chains (illustrative benchmark — to verify on discovery)",
            "Modeled on Fishbowl inventory, QuickBooks accounting, grocery EDI portals, and barcoded freezer pallet tracking",
            "Operates under SQF, HACCP, CFIA SFCR, and Kosher supervision across high-speed sheeting and spiral-freezer lines",
        ],
        "top_opportunities": [
            "Eliminate flour-silo & shortening recipe yield loss between Fishbowl BOMs and mixer batch logs (RecipeGuard)",
            "Catch grocery EDI short-ship deductions, cold-storage fuel surcharges & duplicate freight invoices (CostSentry)",
            "Sync proof-box, spiral-freezer & Kosher parve/dairy changeover windows across shifts (LinePulse)",
            "Automate SQF & CFIA SFCR lot-traceability packets and PlantBeacon Friday plant margin reports (SafeBatch & PlantBeacon)",
        ],
        "agent_deployments": [
            {
                "agent_id": "bom_guard",
                "agent_name": "RecipeGuard",
                "code_name": "BG-01",
                "focus": "Fishbowl BOM Yield & Cold-Dock Receiving Audit",
                "workflow_hook": "Compare bulk flour, butter & yeast dock weights against Fishbowl POs and freezer line batch yields.",
                "est_hours_saved_month": 34.0,
            },
            {
                "agent_id": "cost_sentry",
                "agent_name": "CostSentry",
                "code_name": "CS-02",
                "focus": "Grocery EDI Deductions & Ingredient Price Creep",
                "workflow_hook": "Cross-check QuickBooks AP/AR invoices against EDI ASNs and contracted commodity PO tiers.",
                "est_hours_saved_month": 30.0,
            },
            {
                "agent_id": "line_pulse",
                "agent_name": "LinePulse",
                "code_name": "LP-03",
                "focus": "Spiral-Freezer & Kosher / Allergen Line Sequencing",
                "workflow_hook": "Keep sheeting, proofing, and spiral-freezer schedules synced across shifts with Kosher changeover checks.",
                "est_hours_saved_month": 24.0,
            },
            {
                "agent_id": "quality_shield",
                "agent_name": "SafeBatch",
                "code_name": "QS-04",
                "focus": "SQF & CFIA SFCR Mock-Recall & Barcoded Lot Packets",
                "workflow_hook": "Bind barcoded raw-material lot tags, metal-detector CCP checks, and freezer pallet shipping logs in 1 click.",
                "est_hours_saved_month": 28.0,
            },
            {
                "agent_id": "plant_beacon",
                "agent_name": "PlantBeacon",
                "code_name": "PB-05",
                "focus": "Frozen-Dough Yield & EDI Recovery Scorecards",
                "workflow_hook": "Publish weekly line-by-line yield variance and recovered EDI chargeback briefs to Google Sheets & Docs.",
                "est_hours_saved_month": 16.0,
            },
        ],
        "simulated_findings": [
            {
                "issue_title": "Frozen Butter Block Receiving Weight -4.2% Short vs. Fishbowl PO Receipt",
                "agent_name": "RecipeGuard",
                "exception_type": "quantity_mismatch",
                "estimated_monthly_impact_usd": 3120.0,
                "reclaimed_hours_month": 16.0,
                "source_systems": ["Cold-Dock Scale Log", "Fishbowl PO Receipt"],
                "summary": "Flagged recurring tare-weight variance on imported frozen butter cartons ahead of AP payment release.",
            },
            {
                "issue_title": "Grocery EDI Promotional Allowance Deducted Twice Against QuickBooks Invoice",
                "agent_name": "CostSentry",
                "exception_type": "duplicate_billing",
                "estimated_monthly_impact_usd": 2890.0,
                "reclaimed_hours_month": 14.0,
                "source_systems": ["EDI Remittance Export", "QuickBooks AR Ledger"],
                "summary": "Caught duplicate off-invoice promotional deduction across two consecutive par-baked bread shipments.",
            },
            {
                "issue_title": "SQF & Kosher Lot-Traceability Gap Between Bulk Yeast Lot & Freezer Pallet Tag",
                "agent_name": "SafeBatch",
                "exception_type": "quantity_mismatch",
                "estimated_monthly_impact_usd": 2140.0,
                "reclaimed_hours_month": 18.0,
                "source_systems": ["Barcode Lot Scan CSV", "SQF Batch Log"],
                "summary": "Auto-linked missing yeast lot code to finished freezer pallet #HV-2209 ahead of mock-recall drill.",
            },
        ],
        "est_monthly_savings_usd": 8150.0,
        "est_monthly_hours_saved": 132.0,
    },
    "peelsavory": {
        "slug": "peelsavory",
        "domain": "peelsavory.ca",
        "company_name": "Peel Savory Kitchens & Sauces Ltd. (Illustrative)",
        "subsector": "Kettle Sauces, Prepared Meals & Refrigerated Deli Foods",
        "location": "Brampton, ON (GTA)",
        "erp_stack": ["NetSuite", "Infor Food & Beverage", "Excel & Batch Spreadsheets"],
        "compliance_tags": ["BRCGS", "CFIA SFCR", "Halal", "ISO 22000"],
        "executive_hook": (
            "Bridge NetSuite POs, kettle batch sheets, and BRCGS/CFIA compliance records automatically—"
            "catching dairy/spice price creep and Halal/allergen changeover conflicts."
        ),
        "observed_signals": [
            "Illustrative Brampton prepared-foods & kettle-sauce producer serving GTA grocers and hospitality buyers (illustrative benchmark)",
            "Modeled on NetSuite / Infor Food & Beverage ERP workflows paired with Excel kettle yield and cooler-staging sheets",
            "Strict BRCGS, CFIA SFCR, Halal, and ISO 22000 traceability across dairy, soy, sesame, and wheat allergens",
        ],
        "top_opportunities": [
            "Audit cream, cheese, oil & packaging invoice price drift against contracted NetSuite POs (CostSentry)",
            "Detect kettle cooking shrink, over-portioning & bulk liquid receiving variances vs. recipe standards (RecipeGuard)",
            "Prevent Halal and dairy/sesame allergen changeover conflicts on shared cook-chill lines (LinePulse)",
            "Build 1-click BRCGS / CFIA SFCR mock-recall dossiers and PlantBeacon gross-margin briefings (SafeBatch & PlantBeacon)",
        ],
        "agent_deployments": [
            {
                "agent_id": "cost_sentry",
                "agent_name": "CostSentry",
                "code_name": "CS-02",
                "focus": "NetSuite 3-Way Ingredient & Packaging Invoice Audit",
                "workflow_hook": "Catch cream, cheese, spice, and pouch-film price creep plus unbilled deli seasonal runs.",
                "est_hours_saved_month": 32.0,
            },
            {
                "agent_id": "bom_guard",
                "agent_name": "RecipeGuard",
                "code_name": "BG-01",
                "focus": "Kettle Yield Loss & Bulk Liquid Receiving Variances",
                "workflow_hook": "Cross-check cooking kettle output weights and tank/drum receipts against Infor & Excel batch specs.",
                "est_hours_saved_month": 28.0,
            },
            {
                "agent_id": "line_pulse",
                "agent_name": "LinePulse",
                "code_name": "LP-03",
                "focus": "Cook-Chill Kettle & Halal / Allergen Changeover Sync",
                "workflow_hook": "Flag schedule reroutes that violate Halal or sesame/dairy allergen sanitation sequences.",
                "est_hours_saved_month": 26.0,
            },
            {
                "agent_id": "quality_shield",
                "agent_name": "SafeBatch",
                "code_name": "QS-04",
                "focus": "BRCGS, ISO 22000 & CFIA SFCR Recall-Readiness Packets",
                "workflow_hook": "Bundle cook-temp CCP charts, spice lot COAs, and finished-pouch trace logs into BRCGS audit packets.",
                "est_hours_saved_month": 30.0,
            },
            {
                "agent_id": "plant_beacon",
                "agent_name": "PlantBeacon",
                "code_name": "PB-05",
                "focus": "Prepared-Foods Margin & Shrinkage Reduction Briefings",
                "workflow_hook": "Aggregate kettle yield loss, supplier credits, and QA hours saved into weekly executive Google Docs.",
                "est_hours_saved_month": 16.0,
            },
        ],
        "simulated_findings": [
            {
                "issue_title": "Heavy Cream & Cheddar Price Creep Exceeding Quarterly NetSuite Contract Cap",
                "agent_name": "CostSentry",
                "exception_type": "rate_mismatch",
                "estimated_monthly_impact_usd": 3680.0,
                "reclaimed_hours_month": 16.0,
                "source_systems": ["NetSuite Contract PO Sheet", "Dairy Supplier AP Invoice"],
                "summary": "Caught unapproved dairy surcharge and fuel add-on across 11 weekly refrigerated deliveries.",
            },
            {
                "issue_title": "Kettle Sauce Batch Yield Loss +6.4% Above Standard Fill Spec on Line #2",
                "agent_name": "RecipeGuard",
                "exception_type": "quantity_mismatch",
                "estimated_monthly_impact_usd": 2740.0,
                "reclaimed_hours_month": 15.0,
                "source_systems": ["Infor Batch Log", "Excel Kettle Yield Sheet"],
                "summary": "Isolated recurring pouch over-fill and kettle heel shrink on high-viscosity Alfredo run.",
            },
            {
                "issue_title": "Sesame Sauce Scheduled Prior to Allergen-Free Kettle Run Without Wash Sign-Off",
                "agent_name": "LinePulse",
                "exception_type": "dispatch_discrepancy",
                "estimated_monthly_impact_usd": 2450.0,
                "reclaimed_hours_month": 14.0,
                "source_systems": ["Cook-Chill Production Schedule", "Sanitation Swab Sheet"],
                "summary": "Re-sequenced kettle batch order 24 hours ahead of shift start to avoid emergency CIP downtime.",
            },
        ],
        "est_monthly_savings_usd": 8870.0,
        "est_monthly_hours_saved": 132.0,
    },
    "york-allergen-free": {
        "slug": "york-allergen-free",
        "domain": "york-allergen-free.ca",
        "company_name": "York Allergen-Free Snacks & Milling Inc. (Illustrative)",
        "subsector": "Gluten-Free Granola, Nut-Free Baked Snacks & Specialty Milling",
        "location": "Vaughan, ON (GTA)",
        "erp_stack": ["SAP Business One", "Sage", "Barcode & Lot Traceability", "Excel & Batch Spreadsheets"],
        "compliance_tags": ["Gluten-Free", "Peanut-Free Facility", "Organic", "SQF", "HACCP"],
        "executive_hook": (
            "Protect certified Gluten-Free, Peanut-Free, and Organic integrity across SAP Business One & floor "
            "lot logs while recovering hidden grain shortfalls and co-pack margin leaks."
        ),
        "observed_signals": [
            "Illustrative Vaughan specialty snack & gluten-free bakery producer serving Canadian natural grocers (illustrative benchmark)",
            "Modeled on SAP Business One / Sage financials with barcoded raw-grain lot scanning and Excel QA swab sheets",
            "Maintains certified Gluten-Free, Peanut-Free Facility, Organic, SQF, and HACCP standards",
        ],
        "top_opportunities": [
            "Verify gluten-free oat, seed & maple syrup receiving weights and organic lot COAs (RecipeGuard & SafeBatch)",
            "Catch organic ingredient surcharge creep and unbilled private-label co-pack runs before close (CostSentry)",
            "Enforce Organic-before-Conventional & allergen-validated sequencing across roasting/baking ovens (LinePulse)",
            "Publish weekly PlantBeacon lot-yield, trim-loss & supplier NCR recovery briefs for leadership (PlantBeacon)",
        ],
        "agent_deployments": [
            {
                "agent_id": "quality_shield",
                "agent_name": "SafeBatch",
                "code_name": "QS-04",
                "focus": "Gluten-Free / Peanut-Free / Organic Lot & Swab Packets",
                "workflow_hook": "Connect ELISA allergen swab logs, organic COAs, and barcoded tote IDs into 1-click audit binders.",
                "est_hours_saved_month": 34.0,
            },
            {
                "agent_id": "bom_guard",
                "agent_name": "RecipeGuard",
                "code_name": "BG-01",
                "focus": "Specialty Grain Shortfalls & Baking Moisture/Yield Loss",
                "workflow_hook": "Match bulk grain super-sack scale weights to SAP Business One POs and monitor oven bake-loss targets.",
                "est_hours_saved_month": 30.0,
            },
            {
                "agent_id": "cost_sentry",
                "agent_name": "CostSentry",
                "code_name": "CS-02",
                "focus": "Organic Ingredient Price Creep & Co-Pack Billing Audit",
                "workflow_hook": "Flag unapproved organic/GF commodity premiums and unbilled private-label co-pack pallets in Sage.",
                "est_hours_saved_month": 24.0,
            },
            {
                "agent_id": "line_pulse",
                "agent_name": "LinePulse",
                "code_name": "LP-03",
                "focus": "Organic-First Oven Sequencing & Packaging Line Sync",
                "workflow_hook": "Keep roasting, granola-slab baking, and pouching lines aligned with Organic/GF changeover rules.",
                "est_hours_saved_month": 22.0,
            },
            {
                "agent_id": "plant_beacon",
                "agent_name": "PlantBeacon",
                "code_name": "PB-05",
                "focus": "Specialty Milling & Snack ROI Executive Digest",
                "workflow_hook": "Summarize reclaimed QA binder hours, grain credit memos, and yield savings in a Friday Google Doc.",
                "est_hours_saved_month": 14.0,
            },
        ],
        "simulated_findings": [
            {
                "issue_title": "Gluten-Free Certified Oat Tote Short-Weighted vs. SAP Business One PO Receipt",
                "agent_name": "RecipeGuard",
                "exception_type": "quantity_mismatch",
                "estimated_monthly_impact_usd": 2390.0,
                "reclaimed_hours_month": 14.0,
                "source_systems": ["Dock Scale Slip CSV", "SAP Business One PO Receipt"],
                "summary": "Identified 3.8% net weight shortage across 6 certified gluten-free oat totes before AP settlement.",
            },
            {
                "issue_title": "Organic Maple Syrup Supplier Invoice Billed Above Contracted Rate + Fuel Surcharge",
                "agent_name": "CostSentry",
                "exception_type": "rate_mismatch",
                "estimated_monthly_impact_usd": 1960.0,
                "reclaimed_hours_month": 12.0,
                "source_systems": ["Vendor Blanket PO", "Sage AP Invoice Export"],
                "summary": "Caught unapproved drum surcharge and seasonal price bump prior to monthly AP run.",
            },
            {
                "issue_title": "Missing ELISA Gluten Swab Verification on Packaging Line Changeover Packet",
                "agent_name": "SafeBatch",
                "exception_type": "dispatch_discrepancy",
                "estimated_monthly_impact_usd": 2280.0,
                "reclaimed_hours_month": 20.0,
                "source_systems": ["Barcode Lot Log", "Excel QA Swab Sheet"],
                "summary": "Pre-assembled complete Gluten-Free & Peanut-Free lot trace and flagged 1 missing swab sign-off before shipping.",
            },
        ],
        "est_monthly_savings_usd": 6630.0,
        "est_monthly_hours_saved": 124.0,
    },
    "surati-foods": {
        "slug": "surati-foods",
        "domain": "suratiworld.com",
        "company_name": "Surati Foods (Surati Sweet Mart Ltd.)",
        "subsector": "Specialty Snacks, Sweets, Baked Goods & Cross-Border Food Manufacturing",
        "location": "Scarborough / Toronto, ON & North America",
        "erp_stack": ["Plant ERP / Accounting (to verify)", "EDI & Distributor Orders", "Excel & Batch Spreadsheets"],
        "compliance_tags": ["CFIA SFCR", "HACCP", "SQF", "FDA FSMA (to verify)"],
        "executive_hook": (
            "Start with practical AI education and a 14-day read-only pilot to catch cross-border "
            "ingredient price creep, recipe yield loss, and CFIA/FDA lot-trace gaps across high-SKU lines."
        ),
        "observed_signals": [
            "Family-owned GTA food manufacturer & distributor producing Indian snacks (farsan), sweets (mithai), baked goods, and frozen items",
            "Multi-site North American footprint (Toronto HQ plus US operations) with broad retail & distributor SKU mix (exact ERP stack to verify on discovery)",
            "Cross-border CFIA / FDA allergen & lot-traceability requirements across nuts, dairy, wheat, and sesame lines (to verify on discovery)",
        ],
        "top_opportunities": [
            "Audit bulk gram flour, edible oil, spice & nut receiving weights and recipe yield loss (RecipeGuard)",
            "Catch supplier price creep, duplicate bills, and unbilled wholesale distributor shipments (CostSentry)",
            "Sequence frying, baking, and pouch-packaging lines around nut/dairy allergen washdowns (LinePulse)",
            "Assemble CFIA SFCR & FDA lot-traceability and supplier COA packets in minutes (SafeBatch)",
        ],
        "agent_deployments": [
            {
                "agent_id": "bom_guard",
                "agent_name": "RecipeGuard",
                "code_name": "BG-01",
                "focus": "Bulk Spice, Flour & Oil Receiving + Recipe Yield Variance",
                "workflow_hook": "Compare dock scale weights against POs and track oil/batter absorption and yield loss per batch.",
                "est_hours_saved_month": 36.0,
            },
            {
                "agent_id": "cost_sentry",
                "agent_name": "CostSentry",
                "code_name": "CS-02",
                "focus": "3-Way PO / Receiving / Invoice & Distributor Billing Audit",
                "workflow_hook": "Flag commodity rate creep on imported spices, nuts, and packaging film before AP approval.",
                "est_hours_saved_month": 30.0,
            },
            {
                "agent_id": "line_pulse",
                "agent_name": "LinePulse",
                "code_name": "LP-03",
                "focus": "High-SKU Fryer, Oven & Packaging Line Changeover Sync",
                "workflow_hook": "Align ERP schedules with real floor runs and allergen washdown windows across snack and sweet lines.",
                "est_hours_saved_month": 26.0,
            },
            {
                "agent_id": "quality_shield",
                "agent_name": "SafeBatch",
                "code_name": "QS-04",
                "focus": "Cross-Border CFIA SFCR / FDA Lot Trace & COA Packets",
                "workflow_hook": "Bind raw ingredient COAs, allergen swabs, and finished lot codes into recall-ready packets.",
                "est_hours_saved_month": 32.0,
            },
            {
                "agent_id": "plant_beacon",
                "agent_name": "PlantBeacon",
                "code_name": "PB-05",
                "focus": "Multi-Site Operations & Supply Chain ROI Brief",
                "workflow_hook": "Publish a weekly COO summary of caught margin leaks, yield variance, and reclaimed QA/ops hours.",
                "est_hours_saved_month": 16.0,
            },
        ],
        "simulated_findings": [
            {
                "issue_title": "Bulk Chickpea Flour & Edible Oil Delivery Short-Weighted vs. PO Receipt",
                "agent_name": "RecipeGuard",
                "exception_type": "quantity_mismatch",
                "estimated_monthly_impact_usd": 2950.0,
                "reclaimed_hours_month": 16.0,
                "source_systems": ["Dock Scale Slip CSV", "Purchasing PO Export"],
                "summary": "Illustrative benchmark: flagged 3.4% net weight shortfall across bulk flour and oil totes prior to AP settlement.",
            },
            {
                "issue_title": "Packaging Film & Spice Supplier Invoice Exceeds Contracted Rate Sheet",
                "agent_name": "CostSentry",
                "exception_type": "rate_mismatch",
                "estimated_monthly_impact_usd": 2480.0,
                "reclaimed_hours_month": 14.0,
                "source_systems": ["Vendor Rate Sheet", "AP Invoice CSV"],
                "summary": "Illustrative benchmark: caught unapproved freight surcharge and 6.2% unit-rate creep across 4 supplier invoices.",
            },
            {
                "issue_title": "Cross-Border Lot Packet Missing Nut-Allergen Washdown Sign-Off",
                "agent_name": "SafeBatch",
                "exception_type": "dispatch_discrepancy",
                "estimated_monthly_impact_usd": 2200.0,
                "reclaimed_hours_month": 22.0,
                "source_systems": ["Batch Lot Log", "QA Sanitation Sheet"],
                "summary": "Illustrative benchmark: assembled CFIA/FDA trace packet and held 1 lot for missing allergen verification before dispatch.",
            },
        ],
        "est_monthly_savings_usd": 7630.0,
        "est_monthly_hours_saved": 140.0,
    },
}


def _to_preview_response(raw: dict) -> ProspectPreviewResponse:
    return ProspectPreviewResponse(
        slug=raw["slug"],
        domain=raw["domain"],
        company_name=raw["company_name"],
        subsector=raw["subsector"],
        location=raw["location"],
        erp_stack=list(raw.get("erp_stack") or []),
        compliance_tags=list(raw.get("compliance_tags") or []),
        executive_hook=raw["executive_hook"],
        observed_signals=list(raw.get("observed_signals") or []),
        top_opportunities=list(raw.get("top_opportunities") or []),
        agent_deployments=[ProspectAgentPlan(**a) for a in (raw.get("agent_deployments") or [])],
        simulated_findings=[
            ProspectPreviewFinding(**f, is_simulated=True)
            for f in (raw.get("simulated_findings") or [])
        ],
        est_monthly_savings_usd=float(raw.get("est_monthly_savings_usd") or 0.0),
        est_monthly_hours_saved=float(raw.get("est_monthly_hours_saved") or 0.0),
        pilot_plan=list(raw.get("pilot_plan") or DEFAULT_PILOT_PLAN),
        simulation_notice=raw.get("simulation_notice") or DEFAULT_SIMULATION_NOTICE,
    )


SEEDED_PROSPECT_PREVIEWS: dict[str, ProspectPreviewResponse] = {
    slug: _to_preview_response(payload) for slug, payload in _SEEDED_RAW.items()
}


def build_deterministic_preview_from_payload(req: ProspectPreviewCreate) -> ProspectPreviewResponse:
    """Constructs a tailored read-only Faktry AI Audit Preview for any discovered food manufacturer."""
    slug = normalize_preview_slug(req.slug or req.domain or req.company_name)
    if slug in SEEDED_PROSPECT_PREVIEWS and not req.observed_signals:
        return SEEDED_PROSPECT_PREVIEWS[slug]

    corpus = "\n".join(
        [
            req.company_name,
            req.subsector,
            req.location,
            *(req.observed_signals or []),
            *(req.top_opportunities or []),
        ]
    )
    erp_stack, compliance_tags = detect_erp_and_compliance(corpus)
    clean_domain = req.domain.strip().lower().removeprefix("https://").removeprefix("http://").removeprefix("www.").split("/")[0]

    signals = [str(s).strip() for s in (req.observed_signals or []) if str(s).strip()][:5]
    if not signals:
        signals = [
            f"{req.subsector} producer operating in {req.location or 'North America'} (to verify on discovery)",
            f"Core workflows run across {', '.join(erp_stack[:2])} (to verify on discovery)",
        ]

    opps = [str(o).strip() for o in (req.top_opportunities or []) if str(o).strip()][:4]
    if not opps:
        opps = [
            "3-way ingredient PO, receiving scale & supplier invoice reconciliation without ERP replacement (CostSentry & RecipeGuard)",
            "Allergen-aware line schedule sync & HACCP/CFIA recall-readiness packet assembly (LinePulse & SafeBatch)",
        ]

    agent_deployments = [
        ProspectAgentPlan(
            agent_id="bom_guard",
            agent_name="RecipeGuard",
            code_name="BG-01",
            focus="Receiving Weights, Ingredient Lots & Recipe Yield Variances",
            workflow_hook=f"Cross-check receiving scale slips & batch ingredient consumption against {erp_stack[0]} recipes.",
            est_hours_saved_month=32.0,
        ),
        ProspectAgentPlan(
            agent_id="cost_sentry",
            agent_name="CostSentry",
            code_name="CS-02",
            focus="Ingredient Price Creep, Duplicate Bills & Unbilled Orders",
            workflow_hook="Catch flour, dairy, egg & packaging price drift, duplicate bills, and unbilled wholesale orders prior to AP/AR close.",
            est_hours_saved_month=30.0,
        ),
        ProspectAgentPlan(
            agent_id="line_pulse",
            agent_name="LinePulse",
            code_name="LP-03",
            focus="Line Scheduling & Allergen Changeover Handoff Sync",
            workflow_hook=f"Prevent allergen washdown conflicts and stalled {req.subsector.lower()} batches between office schedules and plant lines.",
            est_hours_saved_month=28.0,
        ),
        ProspectAgentPlan(
            agent_id="quality_shield",
            agent_name="SafeBatch",
            code_name="QS-04",
            focus=(
                f"{compliance_tags[0]} Traceability & Recall-Readiness Packets"
                if compliance_tags
                else "HACCP / CFIA SFCR Traceability & Supplier NCR Packets"
            ),
            workflow_hook="Compile supplier COAs, lot codes, sanitation sign-offs, and vendor shortage claims in 1 click.",
            est_hours_saved_month=26.0,
        ),
        ProspectAgentPlan(
            agent_id="plant_beacon",
            agent_name="PlantBeacon",
            code_name="PB-05",
            focus="Executive Margin Recovery & Weekly Plant ROI Briefs",
            workflow_hook="Roll up caught ingredient overcharges, yield loss, and QA hours saved into a Google Docs executive brief.",
            est_hours_saved_month=18.0,
        ),
    ]

    findings = [
        ProspectPreviewFinding(
            issue_title=f"Commodity Ingredient Unit-Rate & Surcharge Drift vs Contracted PO at {req.company_name}",
            agent_name="CostSentry",
            exception_type="rate_mismatch",
            estimated_monthly_impact_usd=3250.0,
            reclaimed_hours_month=16.0,
            source_systems=[erp_stack[0], "Supplier Invoice Export"],
            summary="Sample benchmark: catches unapproved flour, butter, egg, or packaging surcharges before AP release.",
        ),
        ProspectPreviewFinding(
            issue_title="Receiving Weight Shortfall & Recipe Yield Variance Outside Tolerance",
            agent_name="RecipeGuard",
            exception_type="quantity_mismatch",
            estimated_monthly_impact_usd=2840.0,
            reclaimed_hours_month=18.0,
            source_systems=["Receiving Dock Scale Log", "Batch Recipe / Yield Sheet"],
            summary="Sample benchmark: flags short-weighed raw ingredient deliveries and batch shrink before margin erodes.",
        ),
        ProspectPreviewFinding(
            issue_title=f"Allergen Changeover Drift & Unlinked Lot Traceability in {erp_stack[0]}",
            agent_name="LinePulse",
            exception_type="dispatch_discrepancy",
            estimated_monthly_impact_usd=2150.0,
            reclaimed_hours_month=14.0,
            source_systems=["Production Line Schedule", erp_stack[0]],
            summary="Sample benchmark: surfaces allergen washdown conflicts and reconciles batch lot logs between shifts.",
        ),
    ]

    return ProspectPreviewResponse(
        slug=slug,
        domain=clean_domain or slug,
        company_name=req.company_name.strip(),
        subsector=req.subsector.strip() or "Food & Beverage Manufacturing",
        location=req.location.strip() or "North America",
        erp_stack=erp_stack,
        compliance_tags=compliance_tags,
        executive_hook=(
            f"Run Faktry AI as a zero-disruption read-only sidecar over {req.company_name}'s "
            f"{erp_stack[0]} workflows—catching ingredient cost leaks, yield loss & food-safety bottlenecks in 14 days."
        ),
        observed_signals=signals,
        top_opportunities=opps,
        agent_deployments=agent_deployments,
        simulated_findings=findings,
        est_monthly_savings_usd=8240.0,
        est_monthly_hours_saved=134.0,
        pilot_plan=DEFAULT_PILOT_PLAN,
        simulation_notice=DEFAULT_SIMULATION_NOTICE,
    )


def resolve_preview_by_slug(db: Session, raw_slug: str) -> ProspectPreviewResponse | None:
    """Resolve a prospect preview from database first, then stateless seeded catalog."""
    slug = normalize_preview_slug(raw_slug)
    row = db.query(ProspectPreview).filter(ProspectPreview.slug == slug).first()
    if row is not None:
        try:
            data = json.loads(row.payload_json)
            return ProspectPreviewResponse.model_validate(data)
        except Exception as exc:
            logger.warning("Stored preview payload invalid for slug %s: %s", slug, exc)
    return SEEDED_PROSPECT_PREVIEWS.get(slug)


def upsert_prospect_preview(db: Session, req: ProspectPreviewCreate) -> ProspectPreviewResponse:
    """Create or update a persisted prospect audit preview from lead intelligence."""
    slug = normalize_preview_slug(req.slug or req.domain or req.company_name)
    seeded = SEEDED_PROSPECT_PREVIEWS.get(slug)
    if seeded is not None and not req.observed_signals:
        preview = seeded
    elif seeded is not None:
        generated = build_deterministic_preview_from_payload(req)
        preview = seeded.model_copy(
            update={
                "observed_signals": generated.observed_signals or seeded.observed_signals,
                "top_opportunities": generated.top_opportunities or seeded.top_opportunities,
            }
        )
    else:
        preview = build_deterministic_preview_from_payload(req)

    payload_json = preview.model_dump_json()
    existing = db.query(ProspectPreview).filter(ProspectPreview.slug == preview.slug).first()
    if existing:
        existing.domain = preview.domain
        existing.company_name = preview.company_name
        existing.subsector = preview.subsector
        existing.location = preview.location
        existing.payload_json = payload_json
    else:
        db.add(
            ProspectPreview(
                slug=preview.slug,
                domain=preview.domain,
                company_name=preview.company_name,
                subsector=preview.subsector,
                location=preview.location,
                payload_json=payload_json,
            )
        )
    db.commit()
    return preview
