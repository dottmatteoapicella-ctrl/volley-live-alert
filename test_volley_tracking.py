import unittest
from datetime import datetime, timedelta, timezone

from volley_odds import live_winner
from volley_telegram import alert_text
from volley_tracking import quote_statistics, register, settle, statistics


class TrackingTests(unittest.TestCase):
    def test_tracking(self):
        s={}
        k=register(s,1,"volley3",2,0,["A","B"],1.5,2.0)
        self.assertIsNone(register(s,1,"volley3",2,0,["A","B"],1.5))
        s["alerts"][k]["message_id"]=1
        self.assertEqual(settle(s,1,["B","A"],[1,0]),[])
        self.assertEqual(settle(s,1,["A","B"],[1,0]),[k])
        self.assertEqual(statistics(s)["volley3"]["roi_pct"],100)
        self.assertEqual(statistics(s)["volley1"]["roi_pct"],None)

    def test_selects_fresh_match_winner_and_rejects_set_or_suspended_market(self):
        now = datetime(2026, 12, 4, 10, tzinfo=timezone.utc)
        home = {"group_id": "42", "group_name": "Winner", "market_id": "7", "phase": "inplay",
                "side": "A", "odds_dec": 2.45}
        away = dict(home, side="B", odds_dec=1.60)
        row = dict(home="A", away="B", score="20-25,24-26,3-4",
                   group_status={"42": {"polled_at": now.isoformat()}},
                   quotes=[home, away, dict(away, period="3", odds_dec=1.20),
                           dict(away, phase="prematch", odds_dec=1.25)])
        self.assertEqual(live_winner(row, now)["prices"], [2.45, 1.60])
        self.assertIsNone(live_winner(row, now + timedelta(seconds=91)))
        away["suspended"] = True
        self.assertIsNone(live_winner(row, now))

    def test_inverse_result_uses_price_of_underdog_and_preserves_original_v2(self):
        quote = {"odds": 1.60, "side": 1, "provider": "MoviOdds", "polled_at": "2026-12-04T10:00:00Z"}
        state = {}
        key = register(state, "1", "volley2", 0, 0, ["A", "B"], 1.50)
        row = state["alerts"][key]
        row.update(signal_live_quote=quote, message_id=3)
        settle(state, "1", ["A", "B"], [1, 1, 1], 1)
        rows = [row, dict(row, result=True), dict(row, signal_live_quote=None), dict(row, result=None)]
        stats = quote_statistics(rows)["V2 inversa"]
        self.assertEqual(stats["quoted"], 3)
        self.assertEqual(stats["priced_verified"], 2)
        self.assertAlmostEqual(stats["roi_pct"], -20)
        self.assertEqual(statistics(state)["volley2"]["wins"], 0)
        self.assertIn("Quota live V2 inversa (sfavorita) (bet365): 1.60", alert_text(row))
        self.assertIn("✅ Esito V2 inversa", alert_text(row))
