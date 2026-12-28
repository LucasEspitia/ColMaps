import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import Mock, patch

from rq2 import cache
from rq2.cache_cluster import check_stopped
from rq2.cache_report import report
from rq2.config import DATABASES, REGIONS, load
from rq2.reproduce_import_table import SOURCE, calculate, reproduce
from rq2.reproduction import allocate, describe, emit
from rq2.validation import compare_pois


class Imports(unittest.TestCase):
    def test_archive(self):
        data = calculate(load(SOURCE))
        original = load(SOURCE.with_name("summary.json"))
        self.assertEqual(data["observations"], 8)
        for key, metric in data["metrics"].items():
            baseline = original[key]
            for field in ("mean_speedup", "mean_reduction_percent"):
                self.assertAlmostEqual(metric[field], baseline[field], places=10)
            for dataset in DATABASES:
                stats = metric[dataset]
                old = baseline[dataset]
                self.assertEqual(stats["n"], 4)
                for field in ("mean", "median", "minimum", "maximum"):
                    self.assertAlmostEqual(stats[field], old[field], places=10)
                self.assertAlmostEqual(stats["sample_sd"], old["sample_standard_deviation"])
                self.assertEqual(stats["outliers"], old["potential_outlier_rounds"])
        self.assertEqual(data["metrics"]["osm2pgsql_seconds"]["filtered"]["outliers"], [2])
        self.assertAlmostEqual(data["metrics"]["osm2pgsql_seconds"]["mean_reduction_percent"], 96.12, places=2)
        self.assertAlmostEqual(data["metrics"]["total_seconds"]["mean_reduction_percent"], 94.21, places=2)

    def test_reject_bad_series(self):
        for change in ("extra", "missing", "duplicate", "failed", "mixed", "total"):
            data = load(SOURCE)
            rows = data["runs"]
            if change == "extra":
                rows.append(rows[0])
            elif change == "missing":
                rows.pop()
            elif change == "duplicate":
                rows[0] = rows[1]
            elif change == "failed":
                rows[0]["status"] = "failed"
            elif change == "mixed":
                rows[0]["osm2pgsql_version"] = "1.8.0"
            else:
                rows[0]["total_seconds"] += 1
            with self.assertRaises(ValueError, msg=change):
                calculate(data)

    def test_offline_generation(self):
        with tempfile.TemporaryDirectory() as folder, patch("subprocess.run", side_effect=AssertionError):
            archive = Path(folder)/"measurements.json"
            archive.write_bytes(SOURCE.read_bytes())
            first = reproduce(archive, Path(folder))
            self.assertNotEqual(first, reproduce(archive, Path(folder)))
            self.assertEqual(archive.read_bytes(), SOURCE.read_bytes())
            table = (first/"table.tex").read_text()
            self.assertEqual(table.count(" & 4 & "), 6)
            for text in ("tab:rq2-import-results", "428.286", "27.007", "IQR", "SD", "49.76", "96.12", "94.21"):
                self.assertIn(text, table)
            self.assertEqual(load(first/"summary.json")["observations"], 8)
            self.assertTrue((first/"report.md").exists())

    def test_null_and_empty_validation(self):
        original = load(SOURCE)["round_verifications"][0]
        stats = {k: v for k,v in original.items() if k not in ("round", "equivalent")}
        for side in DATABASES:
            with patch("rq2.validation.psql", return_value=json.dumps({**stats, side+"_invalid":1})) as sql:
                self.assertFalse(compare_pois(DATABASES)["equivalent"])
                self.assertEqual(sql.call_args.args[1].count("ST_IsEmpty"), 4)


class Cache(unittest.TestCase):
    def test_source_busy_except_for_private_reader(self):
        with patch("rq2.cache_cluster.docker", side_effect=["vol", "reader"]):
            check_stopped("reader")
        for reader in (None, "reader"):
            with patch("rq2.cache_cluster.docker", side_effect=["vol", "reader\nother"]):
                with self.assertRaisesRegex(RuntimeError, "in use"):
                    check_stopped(reader)

    def test_reject_migration_003(self):
        indexes = load(cache.AUDIT)["indexes"]
        versions = load(cache.BASE)["sql_server"]
        tables = {r["database"]:r["tables"] for r in load(SOURCE)["runs"]}
        catalogs = {d:dict(database=db, indexes=indexes[d], invalid=0, read_only="on",
                           features=tables[db][0]["row_count"], pois=tables[db][1]["row_count"],
                           **versions[d]) for d,db in DATABASES.items()}
        cache.verify_catalogs(catalogs)
        catalogs["filtered"]["indexes"].append(["osm_features","osm_features_identity_idx","extra"])
        with self.assertRaisesRegex(RuntimeError, "migration 003"):
            cache.verify_catalogs(catalogs)

    def test_failed_reset_has_no_timings(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            case = cache.cases(["bogota"])[0]
            meta = dict(cases=[case], catalogs={"raw":{}}, scheduled=35, blocks=[], status="failed")
            copy = Mock()
            copy.sql.return_value = '"initial"'
            samples = []
            with patch("rq2.cache.snapshot",return_value=dict(started="initial",pages=0)), \
                    patch("rq2.cache.explain") as explain:
                with self.assertRaisesRegex(ValueError,"reused"):
                    cache.measure(copy,meta,samples,directory)
                explain.assert_not_called()
            report(directory,meta,samples)
            self.assertEqual((meta["successful"],meta["failed"],meta["unattempted"]),(0,1,34))
            self.assertFalse((directory/"table.tex").exists())

    def test_queries(self):
        selected = cache.cases(["bogota","leticia"])
        self.assertEqual(len(selected), 4)
        self.assertEqual(len(cache.cases(REGIONS)), 10)
        for case in selected:
            self.assertNotIn("?", case["statement"])
            if case["workload"] == "viewport_200":
                self.assertEqual(case["input"], REGIONS[case["window"]])
                self.assertTrue(case["statement"].endswith("LIMIT 200"))
            else:
                self.assertIn("LEFT JOIN public.osm_features", case["statement"])
        self.assertEqual(selected[1]["input"], ["N", "261187755"])
        blocks = list(cache.schedule(selected))
        self.assertEqual(len(blocks), 48)
        counts = Counter((c["window"],c["workload"],d,w) for c,d,w,i in blocks)
        self.assertTrue(all(n == (1 if k[-1] else 5) for k,n in counts.items()))
        self.assertEqual(Counter(b[1] for b in blocks[::2]), {"raw":12,"filtered":12})

    def test_conditions(self):
        before = dict(pages=0, started="new")
        self.assertEqual(cache.classify(before,"old",[]),cache.COLD)
        self.assertEqual(cache.classify(before,"old",[before]*5),cache.WARM)
        for pre, warm in [(dict(before,pages=1),[]), (dict(before,started="old"),[]),
                          (before,[before]*4), (before,[dict(before,started="other")]*5)]:
            with self.assertRaises(ValueError):
                cache.classify(pre,"old",warm)

    def test_plans(self):
        plan = load(cache.BASE.with_name("plans.json"))[0]["explain"]
        row = cache.parse({}, plan, "viewport_200")
        self.assertEqual(row["execution_ms"],plan["Execution Time"])
        self.assertEqual(row["planning_ms"],plan["Planning Time"])
        self.assertEqual(row["shared_hits"],plan["Plan"]["Shared Hit Blocks"])
        self.assertEqual(row["shared_reads"],plan["Plan"]["Shared Read Blocks"])
        with self.assertRaises(ValueError):
            cache.parse({},plan,"detail_join")

    def test_stats(self):
        stats = describe(enumerate([1,2,3,20],1))
        self.assertEqual(stats["iqr"], 5.5)
        self.assertEqual(stats["outliers"],[4])
        self.assertEqual(stats["mean"],6.5)
        self.assertEqual(stats["median"],2.5)

    def test_append_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with patch("rq2.reproduction.timestamp",return_value="t"), patch("rq2.reproduction.uuid4"):
                first = allocate("cache",folder)
                with self.assertRaises(FileExistsError):
                    allocate("cache",folder)
            rows = [dict(window="bogota",dataset="raw",workload="detail_join",condition=c,
                         iteration=i+1,execution_ms=n,planning_ms=1,shared_hits=2,shared_reads=3)
                    for c,n in ((cache.COLD,5),(cache.WARM,30)) for i in range(n)]
            report(first,dict(status="complete",scheduled=35,blocks=[]),rows)
            self.assertEqual(load(first/"metadata.json")["successful"],35)
            self.assertEqual(load(first/"summary.json")["comparisons"][0]["cold_minus_warm_median_ms"],-25)
            self.assertIn("tab:rq2-cache",(first/"table.tex").read_text())
            with self.assertRaises(FileExistsError):
                emit(first,"table.tex","replacement")
