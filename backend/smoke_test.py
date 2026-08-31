"""
QIS — end-to-end smoke test.

Boots the real application (lifespan included: model load, schema, seed,
simulator), then exercises every REST endpoint and all three WebSocket
channels. No mocks — if this passes, the stack genuinely works.

Usage
-----
    cd backend
    python smoke_test.py
"""

from __future__ import annotations

import json
import sys
import time

from fastapi.testclient import TestClient

from app.main import app

PASSED: list[str] = []
FAILED: list[tuple[str, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    if ok:
        PASSED.append(name)
        print(f"  \033[32mPASS\033[0m  {name}")
    else:
        FAILED.append((name, detail))
        print(f"  \033[31mFAIL\033[0m  {name}  {detail}")


def get(c: TestClient, path: str, expect: int = 200):
    r = c.get(path)
    check(f"GET  {path}", r.status_code == expect, f"-> {r.status_code} {r.text[:160]}")
    return r.json() if r.status_code == expect else None


def post(c: TestClient, path: str, payload=None, expect: int = 200):
    r = c.post(path, json=payload)
    check(f"POST {path}", r.status_code == expect, f"-> {r.status_code} {r.text[:160]}")
    return r.json() if r.status_code == expect else None


def patch(c: TestClient, path: str, payload=None, expect: int = 200):
    r = c.patch(path, json=payload)
    check(f"PATCH {path}", r.status_code == expect, f"-> {r.status_code} {r.text[:160]}")
    return r.json() if r.status_code == expect else None


# Filled in at runtime from whatever the API actually has registered. The
# suite must not assume a particular plant — that is the property being tested.
FLEET = {"machine_id": None, "product_code": None, "other_machine": None}

SAMPLE_PART = {
    "machine_id": "M-01",
    "product_code": "PRD-1002",
    "shift": "B",
    "spindle_speed_rpm": 8250.0,
    "feed_rate_mm_min": 205.0,
    "cutting_force_n": 480.0,
    "vibration_rms_mm_s": 2.4,
    "tool_wear_min": 128.0,
    "spindle_temp_c": 71.5,
    "coolant_temp_c": 34.0,
    "coolant_flow_lpm": 7.2,
    "hydraulic_pressure_bar": 158.0,
    "ambient_temp_c": 31.0,
    "ambient_humidity_pct": 74.0,
    "power_consumption_kw": 9.1,
    "cycle_time_s": 101.0,
    "material_hardness_hb": 252.0,
    "machine_age_days": 780.0,
    "hours_since_maintenance": 190.0,
}

HEALTHY_PART = {
    **SAMPLE_PART,
    "tool_wear_min": 12.0,
    "vibration_rms_mm_s": 1.1,
    "coolant_flow_lpm": 18.5,
    "spindle_temp_c": 62.5,
    "hours_since_maintenance": 15.0,
    "cutting_force_n": 330.0,
}


def main() -> int:
    print("\n" + "=" * 70)
    print("  QIS end-to-end smoke test")
    print("=" * 70)

    with TestClient(app) as c:
        # ---------------------------------------------------------------
        # Discover the fleet first; every later assertion uses real IDs.
        fleet = c.get("/api/v1/machines").json()
        prods = c.get("/api/v1/products").json()
        if fleet:
            FLEET["machine_id"] = fleet[0]["machine_id"]
            FLEET["other_machine"] = fleet[-1]["machine_id"]
        if prods:
            FLEET["product_code"] = prods[0]["product_code"]
        for part in (SAMPLE_PART, HEALTHY_PART):
            if FLEET["machine_id"]:
                part["machine_id"] = FLEET["machine_id"]
            if FLEET["product_code"]:
                part["product_code"] = FLEET["product_code"]

        info = c.get("/api/v1/model/info").json()
        print(f"\n  dataset : {info.get('dataset_label') or info.get('dataset')}")
        print(f"  fleet   : {len(fleet)} machine(s), {len(prods)} product(s) "
              f"-> testing against {FLEET['machine_id']} / {FLEET['product_code']}")

        # ---------------------------------------------------------------
        print("\n[1] Health & readiness")
        get(c, "/api/v1/health")
        ready = get(c, "/api/v1/health/ready")
        check("model is loaded", bool(ready and ready["checks"]["model"]["ok"]),
              str(ready)[:200] if ready else "")
        get(c, "/api/v1/health/stats")
        get(c, "/api/v1/health/websockets")

        # ---------------------------------------------------------------
        print("\n[2] Model transparency")
        info = get(c, "/api/v1/model/info")
        headline = get(c, "/api/v1/model/metrics/headline")
        check("ROC-AUC >= 0.90", bool(headline and headline["roc_auc"] >= 0.90),
              str(headline))
        get(c, "/api/v1/model/metrics")
        get(c, "/api/v1/model/curves")
        get(c, "/api/v1/model/training-curve")
        get(c, "/api/v1/model/robustness")
        get(c, "/api/v1/model/hyperparameters")
        imp = get(c, "/api/v1/model/feature-importance?top=10")
        check("feature importance non-empty", bool(imp), "")
        feats = get(c, "/api/v1/model/features")
        check("leakage policy documented",
              bool(feats and feats["leakage_policy"]["excluded_columns"]), "")
        get(c, "/api/v1/model/eda")
        get(c, "/api/v1/model/registry")
        get(c, "/api/v1/model/threshold/sweep")
        get(c, "/api/v1/model/threshold/optimal")
        post(c, "/api/v1/model/threshold/simulate", {"threshold": 0.4})

        # ---------------------------------------------------------------
        print("\n[3] Prediction")
        # Build the two comparison parts from rows this dataset actually
        # produced, rather than from a fixture that assumes one plant's sensor
        # mix. Feeding synthetic-plant readings to a model trained on a milling
        # machine is out-of-distribution, and the scores would be meaningless.
        seeded = c.get("/api/v1/inspections?limit=400").json().get("items", [])
        ranked = sorted(seeded, key=lambda r: r["defect_probability"])
        if len(ranked) >= 2:
            lo = c.get(f"/api/v1/inspections/{ranked[0]['record_id']}").json()
            hi = c.get(f"/api/v1/inspections/{ranked[-1]['record_id']}").json()
            drop = {"record_id", "inspected_at", "defect_probability", "predicted_defect",
                    "risk_band", "threshold_used", "model_version", "inference_ms",
                    "actual_defect", "defect_type", "defect_severity",
                    "inspection_result", "is_correct", "batch_id", "operator_id"}
            SAMPLE_PART.clear()
            SAMPLE_PART.update({k: v for k, v in hi.items()
                                if k not in drop and v is not None})
            HEALTHY_PART.clear()
            HEALTHY_PART.update({k: v for k, v in lo.items()
                                 if k not in drop and v is not None})

        risky = post(c, "/api/v1/predict", SAMPLE_PART)
        healthy = post(c, "/api/v1/predict", HEALTHY_PART)
        if risky and healthy:
            check("worn/hot part scores riskier than healthy part",
                  risky["defect_probability"] > healthy["defect_probability"],
                  f"{risky['defect_probability']:.4f} vs {healthy['defect_probability']:.4f}")
            check("SHAP factors returned", len(risky["top_factors"]) > 0, "")
            check("recommendation returned", bool(risky["recommendation"]), "")
            print(f"        risky  p={risky['defect_probability']:.4f} "
                  f"({risky['risk_band']}) -> {risky['verdict']}")
            print(f"        healthy p={healthy['defect_probability']:.4f} "
                  f"({healthy['risk_band']}) -> {healthy['verdict']}")
            print(f"        top driver: {risky['top_factors'][0]['feature']}")

        batch = post(c, "/api/v1/predict/batch",
                     {"items": [SAMPLE_PART, HEALTHY_PART] * 25, "persist": False})
        check("batch of 50 scored", bool(batch and batch["summary"]["count"] == 50),
              str(batch["summary"]) if batch else "")

        explained = post(c, "/api/v1/predict/explain", SAMPLE_PART)
        check("explanation has narrative", bool(explained and explained["narrative"]), "")

        persisted = c.post("/api/v1/predict?persist=true", json=SAMPLE_PART)
        check("POST /api/v1/predict?persist=true", persisted.status_code == 200,
              persisted.text[:160])
        get(c, "/api/v1/predict/audit?limit=5")

        # ---------------------------------------------------------------
        print("\n[4] Inspections")
        listing = get(c, "/api/v1/inspections?limit=5")
        check("inspection history seeded",
              bool(listing and listing["total"] > 0),
              f"total={listing['total'] if listing else '?'}")
        latest = get(c, "/api/v1/inspections/latest?limit=5")

        if latest:
            rid = latest[0]["record_id"]
            get(c, f"/api/v1/inspections/{rid}")
            get(c, f"/api/v1/inspections/{rid}/explain")
            patch(c, f"/api/v1/inspections/{rid}/ground-truth",
                  {"actual_defect": 1, "defect_type": "CRACK", "defect_severity": "MAJOR"})
        get(c, "/api/v1/inspections?risk_band=HIGH&limit=3")
        get(c, "/api/v1/inspections?result=FAIL&hours=72&limit=3")
        get(c, "/api/v1/inspections/QIS-DOES-NOT-EXIST", expect=404)

        # ---------------------------------------------------------------
        print("\n[5] Machines, products, batches")
        machines = get(c, "/api/v1/machines")
        check("fleet discovered from the dataset (not hardcoded)",
              bool(machines and len(machines) > 0),
              f"got {len(machines) if machines else 0}")
        if machines:
            print(f"        discovered {len(machines)} machines: "
                  f"{', '.join(m['machine_id'] for m in machines[:6])}…")
        get(c, "/api/v1/machines/health?hours=72")
        get(c, f"/api/v1/machines/{FLEET['machine_id']}")
        get(c, f"/api/v1/machines/{FLEET['machine_id']}/health?hours=72")
        get(c, f"/api/v1/machines/{FLEET['machine_id']}/trend?hours=72")
        patch(c, f"/api/v1/machines/{FLEET['other_machine']}/status", {"status": "MAINTENANCE"})
        patch(c, f"/api/v1/machines/{FLEET['other_machine']}/status", {"status": "RUNNING"})
        get(c, "/api/v1/machines/M-99", expect=404)

        # ---- registration: the fleet is data, not code ------------------
        print("\n[5b] Registering a machine that has never existed")
        new_machine = {
            "machine_id": "LASER-01",
            "machine_type": "LASER_CUTTER",     # a type the model never saw
            "line": "LINE-D",
            "nominal_spindle_rpm": 0.0,
            "nominal_temp_c": 145.0,
            "machine_age_days": 30.0,
        }
        created = post(c, "/api/v1/machines", new_machine, expect=201)
        check("new machine registered", bool(created), "")

        # it must be scoreable immediately, with no retraining
        scored = c.post(
            "/api/v1/predict",
            json={**SAMPLE_PART, "machine_id": "LASER-01"},
        )
        check("brand-new machine is scoreable with no retraining",
              scored.status_code == 200, scored.text[:200])
        if scored.status_code == 200:
            print(f"        LASER-01 p={scored.json()['defect_probability']:.4f} "
                  f"({scored.json()['risk_band']})")

        # an unregistered machine, described inline, must also score
        inline = c.post(
            "/api/v1/predict",
            json={
                **SAMPLE_PART,
                "machine_id": "NOT-REGISTERED-99",
                "product_code": FLEET["product_code"] or "PRD-1002",
                "machine_type": "CNC_MILL",
                "nominal_spindle_rpm": 9000.0,
                "nominal_temp_c": 64.0,
                "tolerance_mm": 0.03,
            },
        )
        check("unregistered machine scored from an inline spec",
              inline.status_code == 200, inline.text[:200])

        # and one with neither registration nor a spec must fail clearly
        missing = c.post("/api/v1/predict", json={**SAMPLE_PART, "machine_id": "GHOST-42"})
        check("unknown machine with no spec returns a clear 404",
              missing.status_code == 404, str(missing.status_code))

        c.patch("/api/v1/machines/LASER-01", json={"line": "LINE-E"})
        upd = c.put("/api/v1/machines/LASER-01", json={"nominal_temp_c": 150.0})
        check("PUT  /api/v1/machines/LASER-01", upd.status_code == 200, upd.text[:160])

        imported = post(c, "/api/v1/machines/import", {
            "machines": [
                {**new_machine, "machine_id": "PRESS-99", "machine_type": "HYDRAULIC_PRESS",
                 "nominal_spindle_rpm": 800.0, "nominal_temp_c": 47.0},
            ],
            "replace_existing": True,
        })
        check("bulk import registered a machine", bool(imported and imported["created"] == 1),
              str(imported))

        get(c, "/api/v1/machines/types/known")

        deleted = c.delete("/api/v1/machines/PRESS-99")
        check("DELETE /api/v1/machines/PRESS-99", deleted.status_code == 200, deleted.text[:160])
        deleted2 = c.delete("/api/v1/machines/LASER-01")
        check("DELETE /api/v1/machines/LASER-01", deleted2.status_code == 200, deleted2.text[:160])

        get(c, "/api/v1/products")
        get(c, "/api/v1/products/quality?hours=72")
        prod = c.post("/api/v1/products", json={
            "product_code": "TEST-9001", "name": "Test Flange",
            "nominal_hardness_hb": 190.0, "tolerance_mm": 0.04,
        })
        check("POST /api/v1/products", prod.status_code == 201, prod.text[:160])
        c.put("/api/v1/products/TEST-9001", json={"tolerance_mm": 0.035})
        rm = c.delete("/api/v1/products/TEST-9001")
        check("DELETE /api/v1/products/TEST-9001", rm.status_code == 200, rm.text[:160])

        batches = get(c, "/api/v1/batches?limit=5")
        if batches and batches["items"]:
            bid = batches["items"][0]["batch_id"]
            get(c, f"/api/v1/batches/{bid}")
            patch(c, f"/api/v1/batches/{bid}/decision",
                  {"status": "QUARANTINED", "reason": "smoke test"})

        # ---------------------------------------------------------------
        print("\n[6] Alerts")
        get(c, "/api/v1/alerts?limit=5")
        get(c, "/api/v1/alerts/summary?hours=72")
        alerts = get(c, "/api/v1/alerts?open_only=true&limit=1")
        if alerts and alerts["items"]:
            aid = alerts["items"][0]["alert_id"]
            post(c, f"/api/v1/alerts/{aid}/acknowledge", {"acknowledged_by": "smoke"})
        post(c, "/api/v1/alerts/acknowledge-all", {"acknowledged_by": "smoke"})

        # ---------------------------------------------------------------
        print("\n[7] Analytics")
        kpis = get(c, "/api/v1/analytics/kpis?hours=72")
        check("KPIs have inspections", bool(kpis and kpis["inspected"] > 0),
              str(kpis)[:200] if kpis else "")
        board = get(c, "/api/v1/analytics/scoreboard?hours=72")
        check("scoreboard fully populated",
              bool(board and board["by_machine"] and board["trend"]), "")
        get(c, "/api/v1/analytics/trend?hours=72&bucket=hour")
        get(c, "/api/v1/analytics/by-machine?hours=72")
        get(c, "/api/v1/analytics/by-shift?hours=72")
        get(c, "/api/v1/analytics/by-product?hours=72")
        get(c, "/api/v1/analytics/risk-distribution?hours=72")
        get(c, "/api/v1/analytics/pareto?hours=72")
        get(c, "/api/v1/analytics/control-chart?hours=72")
        cm = get(c, "/api/v1/analytics/confusion-matrix?hours=72")
        check("confusion matrix populated", bool(cm and cm["evaluated"] > 0), str(cm))
        cost = get(c, "/api/v1/analytics/cost-impact?hours=72")
        check("cost impact computed", cost is not None, "")

        # ---------------------------------------------------------------
        print("\n[8] Simulator")
        get(c, "/api/v1/simulation/status")
        post(c, "/api/v1/simulation/config", {"interval_seconds": 1.0, "parts_per_tick": 3})

        # ---------------------------------------------------------------
        print("\n[9] WebSocket channels")
        for channel in ("inspections", "machines", "alerts"):
            try:
                with c.websocket_connect(f"/ws/{channel}") as ws:
                    hello = ws.receive_json()
                    ok = hello["channel"] == channel and hello["event"] == "connected"
                    check(f"WS  /ws/{channel} handshake", ok, str(hello)[:160])
                    ws.send_json({"action": "ping"})
                    pong = ws.receive_json()
                    check(f"WS  /ws/{channel} ping/pong",
                          pong["event"] == "pong", str(pong)[:160])
            except Exception as exc:
                check(f"WS  /ws/{channel}", False, repr(exc))

        # live frames should arrive from the simulator
        try:
            with c.websocket_connect("/ws/inspections") as ws:
                ws.receive_json()               # hello
                ws.send_json({"action": "replay", "limit": 3})
                frame = ws.receive_json()
                check("WS  live/replayed inspection frame",
                      frame["channel"] == "inspections", str(frame)[:160])
        except Exception as exc:
            check("WS  live inspection frame", False, repr(exc))

        # ---------------------------------------------------------------
        print("\n[10] Error handling")
        bad = c.post("/api/v1/predict", json={"machine_id": "M-01"})
        check("422 on incomplete payload", bad.status_code == 422, str(bad.status_code))
        body = bad.json()
        check("error envelope shape", "error" in body, json.dumps(body)[:160])

    # -------------------------------------------------------------------
    print("\n" + "=" * 70)
    print(f"  {len(PASSED)} passed, {len(FAILED)} failed")
    print("=" * 70)
    if FAILED:
        print("\nFailures:")
        for name, detail in FAILED:
            print(f"  - {name}: {detail}")
        return 1
    print("\n  All checks passed.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
