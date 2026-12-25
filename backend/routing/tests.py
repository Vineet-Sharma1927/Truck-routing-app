from django.test import SimpleTestCase
from routing.services.risk_engine import (
    evaluate_checkpoint_risk,
    rank_routes,
    RiskLevel,
)


class RiskEngineTests(SimpleTestCase):
    def test_wind_load_rules(self):
        # >= 55 mph is No Travel for any load
        res = evaluate_checkpoint_risk(55, 0, 0, 10000)
        self.assertEqual(res["risk_score"], RiskLevel.NO_TRAVEL)

        # 45-54 mph + >30,000 lb -> No Travel
        res = evaluate_checkpoint_risk(48, 0, 0, 35000)
        self.assertEqual(res["risk_score"], RiskLevel.NO_TRAVEL)

        # 45-54 mph + <=30,000 lb -> Severe
        res = evaluate_checkpoint_risk(48, 0, 0, 30000)
        self.assertEqual(res["risk_score"], RiskLevel.SEVERE)

        # 35-44 mph + >40,000 lb -> Severe
        res = evaluate_checkpoint_risk(40, 0, 0, 45000)
        self.assertEqual(res["risk_score"], RiskLevel.SEVERE)

        # 35-44 mph + <=40,000 lb -> High
        res = evaluate_checkpoint_risk(40, 0, 0, 40000)
        self.assertEqual(res["risk_score"], RiskLevel.HIGH)

    def test_rain_and_snow_thresholds(self):
        self.assertEqual(evaluate_checkpoint_risk(10, 1.05, 0, 20000)["risk_score"], RiskLevel.NO_TRAVEL)
        self.assertEqual(evaluate_checkpoint_risk(10, 0.60, 0, 20000)["risk_score"], RiskLevel.SEVERE)
        self.assertEqual(evaluate_checkpoint_risk(10, 0, 3.1, 20000)["risk_score"], RiskLevel.NO_TRAVEL)
        self.assertEqual(evaluate_checkpoint_risk(10, 0, 1.5, 20000)["risk_score"], RiskLevel.HIGH)

    def test_route_ranking_priority(self):
        routes = [
            {
                "id": "fast_but_severe",
                "duration_seconds": 3600,
                "risk_summary": {"no_travel_miles": 0, "severe_miles": 25, "high_miles": 0, "avg_risk": 1.5},
            },
            {
                "id": "slower_but_safe",
                "duration_seconds": 5400,
                "risk_summary": {"no_travel_miles": 0, "severe_miles": 0, "high_miles": 10, "avg_risk": 1.8},
            },
            {
                "id": "no_travel_route",
                "duration_seconds": 3000,
                "risk_summary": {"no_travel_miles": 10, "severe_miles": 0, "high_miles": 0, "avg_risk": 1.2},
            },
        ]
        ranked = rank_routes(routes)
        self.assertEqual(ranked[0]["id"], "slower_but_safe")
        self.assertEqual(ranked[1]["id"], "fast_but_severe")
        self.assertEqual(ranked[2]["id"], "no_travel_route")
        self.assertTrue(ranked[0]["is_recommended"])