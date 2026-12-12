"""Test P5 dengan dummy data, CSV, dan output XML SUMO."""

from pathlib import Path
import tempfile
import unittest

from evaluation import compare_models, dummy_dataset, evaluate, evaluate_sumo, jains_index, load_csv, save_csv


class EvaluationTest(unittest.TestCase):
    def test_readme_4d_interface(self):
        res = evaluate(
            waiting_time=[10, 20, 15, 15],
            queue_length=[4, 8, 6, 6],
            travel_time=[40, 50, 45, 45],
            throughput=1600,
            phase_delays=[25, 25, 25, 25],
        )
        self.assertEqual(res["avg_waiting_s"], 15.0)
        self.assertEqual(res["avg_queue_m"], 6.0)
        self.assertEqual(res["total_travel_time_s"], 180.0)
        self.assertEqual(res["throughput_veh_h"], 1600.0)
        self.assertEqual(res["fairness_entropy"], 1.0)
        self.assertEqual(res["fairness_jain"], 1.0)
        self.assertEqual(res["disparity_ratio"], 1.0)

    def test_fairness_drops_on_unequal_delays(self):
        self.assertLess(jains_index([100, 20, 20, 20]), jains_index([40, 40, 40, 40]))
        res = evaluate(10, 5, 100, 1000, [100, 20, 20, 20])
        self.assertEqual(res["disparity_ratio"], 5.0)

    def test_sumo_xml_parser(self):
        trip_xml = """<tripinfos>
            <tripinfo id="u_N_S.0" depart="0" arrival="50" duration="50" waitingTime="10" timeLoss="18" departDelay="2"/>
            <tripinfo id="u_E_S.0" depart="-1" arrival="-1" duration="0" waitingTime="0" timeLoss="0" departDelay="40"/>
        </tripinfos>"""
        queue_xml = """<queue-export>
            <data timestep="0"><lanes><lane id="N2C_0" queueing_length="12"/></lanes></data>
        </queue-export>"""
        with tempfile.TemporaryDirectory() as d:
            t_path, q_path = Path(d) / "trip.xml", Path(d) / "queue.xml"
            t_path.write_text(trip_xml, encoding="utf-8")
            q_path.write_text(queue_xml, encoding="utf-8")
            res = evaluate_sumo(t_path, q_path, duration_s=1800.0)
        self.assertEqual(res["throughput_veh_h"], 2.0)
        self.assertEqual(res["total_travel_time_s"], 92.0)
        self.assertEqual(res["avg_queue_m"], 3.0)

    def test_dummy_csv_and_comparison(self):
        rows = dummy_dataset(seeds=(1, 2))
        with tempfile.TemporaryDirectory() as d:
            csv_path = Path(d) / "runs.csv"
            save_csv(rows, csv_path)
            loaded = load_csv(csv_path)
        summary = {
            (r["scenario"], r["model"]): r
            for r in compare_models(loaded)
        }
        self.assertGreater(summary[("unbalanced", "ttt")]["ttt_gain_pct"], 0)
        self.assertLess(
            summary[("unbalanced", "shannon")]["disparity_ratio"],
            summary[("unbalanced", "ttt")]["disparity_ratio"],
        )


if __name__ == "__main__":
    unittest.main()
