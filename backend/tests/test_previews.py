from backend.app.services.prospect_previews import (
    detect_erp_and_compliance,
    normalize_preview_slug,
)


def test_seeded_food_manufacturing_prospect_previews(client):
    expected_slugs = [
        "niche-bakeries",
        "humbervalleyfoods",
        "peelsavory",
        "york-allergen-free",
    ]
    for slug in expected_slugs:
        res = client.get(f"/api/previews/{slug}")
        assert res.status_code == 200, f"Missing preview for {slug}"
        data = res.json()
        assert data["slug"] == slug
        assert data["company_name"]
        assert len(data["agent_deployments"]) == 5
        agent_names = {a["agent_name"] for a in data["agent_deployments"]}
        assert agent_names == {
            "RecipeGuard",
            "CostSentry",
            "LinePulse",
            "SafeBatch",
            "PlantBeacon",
        }
        agent_ids = {a["agent_id"] for a in data["agent_deployments"]}
        assert agent_ids == {
            "bom_guard",
            "cost_sentry",
            "line_pulse",
            "quality_shield",
            "plant_beacon",
        }
        assert len(data["simulated_findings"]) >= 3
        assert all(item["is_simulated"] is True for item in data["simulated_findings"])
        assert "Simulation" in data["simulation_notice"]
        assert data["est_monthly_hours_saved"] == sum(
            a["est_hours_saved_month"] for a in data["agent_deployments"]
        )
        assert data["est_monthly_savings_usd"] == sum(
            f["estimated_monthly_impact_usd"] for f in data["simulated_findings"]
        )

    # Niche Bakeries Corp. must remain explicitly illustrative / honest about discovery signals
    niche = client.get("/api/previews/niche-bakeries").json()
    assert niche["company_name"] == "Niche Bakeries Corp."
    assert len(niche["observed_signals"]) >= 2
    assert all("(to verify on discovery)" in sig for sig in niche["observed_signals"])

    # Domain-like slugs normalize cleanly and empty values keep custom-plant fallback
    alias_res = client.get("/api/previews/niche-bakeries.ca")
    assert alias_res.status_code == 200
    assert alias_res.json()["slug"] == "niche-bakeries"
    assert normalize_preview_slug("") == "custom-plant"


def test_unknown_preview_returns_404_and_generate_food_preview_works(client, auth_headers):
    miss = client.get("/api/previews/nonexistent-plant-999")
    assert miss.status_code == 404

    gen = client.post(
        "/api/previews/generate",
        headers=auth_headers,
        json={
            "domain": "https://www.ontarioartisanbakery.ca",
            "company_name": "Ontario Artisan Bakery Ltd.",
            "subsector": "Commercial Bakery & Specialty Pastry",
            "location": "Toronto, ON",
            "observed_signals": [
                "Runs Fishbowl and QuickBooks with EDI grocery orders and HACCP / CFIA SFCR traceability"
            ],
            "top_opportunities": [
                "Catch flour & butter price creep and automate SQF recall-readiness packets"
            ],
        },
    )
    assert gen.status_code == 200
    created = gen.json()
    assert created["slug"] == "ontarioartisanbakery"
    assert "Fishbowl" in created["erp_stack"]
    assert "QuickBooks" in created["erp_stack"]
    assert "EDI" in created["erp_stack"]
    assert "HACCP" in created["compliance_tags"]
    assert "CFIA SFCR" in created["compliance_tags"]
    assert "SQF" in created["compliance_tags"]
    assert {a["agent_name"] for a in created["agent_deployments"]} == {
        "RecipeGuard",
        "CostSentry",
        "LinePulse",
        "SafeBatch",
        "PlantBeacon",
    }

    fetch_back = client.get("/api/previews/ontarioartisanbakery")
    assert fetch_back.status_code == 200
    assert fetch_back.json()["company_name"] == "Ontario Artisan Bakery Ltd."


def test_detect_erp_and_compliance_food_patterns():
    systems, certs = detect_erp_and_compliance(
        "Uses NetSuite, SAP Business One, Sage, Infor, Excel spreadsheets, and barcode lot traceability "
        "under BRCGS, Organic, Halal, Kosher, Gluten-free."
    )
    assert "NetSuite" in systems
    assert "SAP Business One" in systems
    assert "Sage" in systems
    assert "Infor Food & Beverage" in systems
    assert "Barcode & Lot Traceability" in systems
    assert certs == ["BRCGS", "Organic", "Halal", "Kosher", "Gluten-Free"]

    _, extra_certs = detect_erp_and_compliance(
        "Certified SQF, HACCP, CFA SFCR, ISO 22000, and Peanut-free facility."
    )
    assert extra_certs == ["SQF", "HACCP", "CFIA SFCR", "ISO 22000", "Peanut-Free Facility"]

    # Ensure common food words don't trigger false positives on EDI/Sage/Infor
    fallback_systems, no_certs = detect_erp_and_compliance(
        "Wholesale ingredient usage and supplier credit information without software listed."
    )
    assert fallback_systems == [
        "Existing Bakery / Plant ERP",
        "Production & Receiving Spreadsheets",
    ]
    assert no_certs == []
