import csv
from unittest import TestCase
from unittest.mock import patch

from rq2.config import CONFIG, DATABASES, HERE, REGIONS, RESULTS, load
from rq2.metrics import summarize
from rq2.runner import pair_order
from rq2.spatial import queries
from rq2.validation import compare_pois, verified_cohort


class FrameworkTests(TestCase):
    def test_schedule(self):
        self.assertEqual([pair_order(i, imports=True)[0] for i in range(4)],
                         ["raw", "filtered", "filtered", "raw"])
        self.assertEqual(sum(pair_order(i)[0] == "raw" for i in range(30)), 15)

    def test_regions_and_workloads(self):
        self.assertEqual(REGIONS, load(HERE / "windows.json"))
        source = HERE.parents[1] / "backend/src/poi/repositories/pois.repository.ts"
        statements = queries(source)
        self.assertTrue(statements["viewport_200"].endswith("LIMIT 200"))
        self.assertIn("ST_Intersects", statements["viewport_count"])
        self.assertNotIn("LIMIT", statements["viewport_count"])
        self.assertIn("LEFT JOIN public.osm_features", statements["detail_join"])

    def test_recompute_archived_statistics(self):
        root = RESULTS / "query/sql/20261202033556"
        with (root / "samples.csv").open(newline="", encoding="utf-8") as stream:
            rows = [dict(row, value=float(row["latency_ms"]), sample=int(row["sample"]), unit="ms")
                    for row in csv.DictReader(stream)]
        current = summarize(rows)
        previous = load(root / "summary.json")
        self.assertEqual(len(current), len(previous))
        for actual, expected in zip(current, previous, strict=True):
            self.assertEqual(actual["n"], 30)
            for key in ("median", "mean", "p95", "sample_sd"):
                self.assertAlmostEqual(actual[key], expected[key + "_ms"])

    def test_poi_validation(self):
        self.assertIn(CONFIG["series"], verified_cohort()["record"])
        with patch("rq2.validation.psql", return_value='{"matched_ids":187787,"raw_only":0}') as sql:
            self.assertTrue(compare_pois(DATABASES)["equivalent"])
        self.assertEqual(sql.call_args.args[0], DATABASES["raw"])
        self.assertIn(f"dbname={DATABASES['filtered']} ", sql.call_args.args[1])
    def test_import_one_and_four_use_the_same_path(self):
        from types import SimpleNamespace
        from unittest.mock import Mock

        from rq2 import imports

        inputs = load(RESULTS / CONFIG["historical_preparation"] / "configuration.json")["inputs"]
        compare = {"matched_ids": 187787, "equivalent": True}
        def fingerprint(path):
            if path.name == imports.FILTERED_NAME:
                return inputs["regenerated_filtered"]
            return inputs.get(path.name, {"bytes": 0, "sha256": "test"})

        def measure(database, entry, directory, migrations, pbf):
            entry.update(osm2pgsql_seconds=1, poi_generation_seconds=2, total_seconds=3)

        for repetitions in (1, 4):
            rows = []
            manifest = {"run_id": "test", "software": {}, "environment": {}, "databases": []}
            with patch.multiple(imports,
                run=Mock(side_effect=['{"NCPU":6,"MemTotal":8589934592,"ServerVersion":"test"}', "image", "image", "image"]),
                docker_compose=Mock(side_effect=["", "filesystem 1 1 30000000 0% /"]),
                verify_importer=Mock(return_value={"version": CONFIG["osm2pgsql"]}),
                psql=Mock(return_value="test"), tool=Mock(return_value="test"),
                fingerprint=Mock(side_effect=fingerprint), measure=Mock(side_effect=measure),
                timed=Mock(return_value=4.5), compare_pois=Mock(return_value=compare),
                compare_filtered_artifact=Mock(return_value={"object_stream_equal": True}),
            ), patch("rq2.imports.shutil.disk_usage", return_value=SimpleNamespace(free=30*1024**3)), \
                    patch("rq2.runner.save"):
                imports.experiment(SimpleNamespace(repetitions=repetitions, preparation=None, smoke=False),
                                   RESULTS / "runs/test", manifest, rows)
                self.assertEqual(imports.measure.call_count, repetitions * 2)
                self.assertEqual(imports.compare_pois.call_count, repetitions)
                self.assertEqual(imports.timed.call_count, int(repetitions == 1))
            self.assertEqual(len(rows), repetitions * 6)
            actual = [r["dataset"] for r in rows if r["workload"] == "osm2pgsql"]
            self.assertEqual(actual, [v for i in range(repetitions) for v in pair_order(i, imports=True)])
