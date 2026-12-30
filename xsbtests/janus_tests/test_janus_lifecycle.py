"""General Janus regressions; run from this directory with the configured Python.

Subprocess isolation makes each failure independent of earlier engine state.
No clingo dependency. Failures must not be converted to expected failures.
"""
import gc
from pathlib import Path
import subprocess
import sys
import unittest

class JanusLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import janus_xsb
        import janus_lifecycle
        cls.janus = janus_xsb
        cls.resources = janus_lifecycle
        cls.janus.consult("janus_lifecycle.P")

    def assert_error(self, action, message):
        with self.assertRaises(Exception) as raised:
            action()
        self.assertNotIsInstance(raised.exception, SystemError)
        self.assertIn(message, str(raised.exception))

    def recover(self):
        self.assertEqual(self.janus.query_once("X is 6*7")["X"], 42)

    def test_exception_value_is_copied(self):
        value = self.janus.query_once("janus_lifecycle:caught_value(V)")["V"]
        self.assertIsInstance(value, str)
        self.assertIn("ValueError", value)
        self.assertIn("100%", value)
        self.assertEqual(self.resources.retained(), 0)

    def test_command_exception(self):
        self.assert_error(lambda: self.janus.cmd("janus_lifecycle", "prolog_error"),
                          "janus_lifecycle_prolog_error")
        self.recover()

    def test_legacy_next_shape(self):
        query = self.janus.query("janus_lifecycle:plain_answers(X)")
        self.assertEqual(query.next(), {"X": 1})
        self.assertEqual(query.next(), {"X": 2})
        self.assertIsNone(query.next())
        self.recover()

    def test_overlapping_query_rejected(self):
        first = self.janus.query("janus_lifecycle:answers(X)")
        next(first)
        second = self.janus.query("janus_lifecycle:answers(X)")
        self.assert_error(lambda: next(second), "already open")
        second.close()
        self.assertEqual(next(first)["X"], 2)
        first.close()
        self.assertEqual(len(self.resources.active), 0)
        self.recover()

    def check_overlap(self, owner, competitor, resume):
        if owner == "query":
            iterator = self.janus.query("janus_lifecycle:plain_answers(X)")
            key = "X"
        else:
            iterator = self.janus.apply("janus_lifecycle", "plain_answers")
            key = "return"
        self.recover()  # An unstarted iterator has no query to protect.
        self.assertEqual(next(iterator), {key: 1, "truth": True})
        with self.assertRaisesRegex(RuntimeError, "already open"):
            if competitor == "query_once":
                self.janus.query_once("X is 6*7")
            else:
                self.janus.apply_once("jns_test", "simple_call", 41)
        if resume:
            self.assertEqual(next(iterator), {key: 2, "truth": True})
        iterator.close()
        self.assertIsNone(iterator.next())
        self.recover()

    def test_query_once_resume_query(self):
        self.check_overlap("query", "query_once", resume=True)

    def test_query_once_close_query(self):
        self.check_overlap("query", "query_once", resume=False)

    def test_apply_once_preserves_open_query(self):
        self.check_overlap("query", "apply_once", resume=True)

    def test_apply_once_close_query(self):
        self.check_overlap("query", "apply_once", resume=False)

    def test_query_once_resume_apply(self):
        self.check_overlap("apply", "query_once", resume=True)

    def test_query_once_close_apply(self):
        self.check_overlap("apply", "query_once", resume=False)

    def test_apply_once_resume_apply(self):
        self.check_overlap("apply", "apply_once", resume=True)

    def test_apply_once_close_apply(self):
        self.check_overlap("apply", "apply_once", resume=False)

    def test_empty_delay_list_is_a_list(self):
        answer = self.janus.query_once("janus_lifecycle:plain_answers(X)",
                                       truth_vals=self.janus.DELAY_LISTS)
        self.assertEqual(answer["DelayList"], [])
        self.recover()

    def test_same_interpreter(self):
        actual = self.janus.query_once("janus_lifecycle:identity(I)")["I"]
        self.assertEqual(actual, self.resources.identity())

    def test_callback_exception(self):
        self.assert_error(lambda: self.janus.query_once("janus_lifecycle:callback_error"),
                          "janus lifecycle injected error")
        self.recover()

    def test_prolog_exception(self):
        self.assert_error(lambda: self.janus.query_once("janus_lifecycle:prolog_error"),
                          "janus_lifecycle_prolog_error")
        self.recover()

    def test_caught_exception_releases_traceback(self):
        for _ in range(25):
            self.assertTrue(self.janus.query_once("janus_lifecycle:caught_error")["truth"])
        self.assertEqual(self.resources.retained(), 0)
        self.recover()

    def test_query_close(self):
        query = self.janus.query("janus_lifecycle:answers(X)")
        self.assertEqual(next(query)["X"], 1)
        self.assertEqual(len(self.resources.active), 1)
        query.close()
        self.assertEqual(len(self.resources.active), 0)
        query.close()
        self.assertEqual(list(query), [])
        self.recover()

    def test_apply_close(self):
        query = self.janus.apply("janus_lifecycle", "answers")
        self.assertEqual(next(query)["return"], 1)
        query.close()
        self.assertEqual(len(self.resources.active), 0)
        self.assertEqual(list(query), [])
        self.recover()

    def test_unstarted_close(self):
        query = self.janus.query("janus_lifecycle:answers(X)")
        query.close()
        self.assertEqual(list(query), [])
        self.assertEqual(len(self.resources.active), 0)
        self.recover()

    def test_abandoned_query(self):
        query = self.janus.query("janus_lifecycle:answers(X)")
        next(query)
        del query
        gc.collect()
        self.assertEqual(len(self.resources.active), 0)
        self.recover()

    def test_external_close_and_stale_object(self):
        old = self.janus.query("janus_lifecycle:answers(X)")
        next(old)
        self.janus.close_query()
        new = self.janus.query("janus_lifecycle:answers(X)")
        next(new)
        old.close()
        self.assertEqual(len(self.resources.active), 1)
        self.assertEqual(next(new)["X"], 2)
        new.close()
        self.assertEqual(len(self.resources.active), 0)
        self.recover()

    def test_exhaustion(self):
        self.assertEqual([a["X"] for a in self.janus.query(
            "janus_lifecycle:answers(X)")], [1, 2])
        self.assertEqual(len(self.resources.active), 0)
        self.recover()

    def test_next_exception(self):
        query = self.janus.query("janus_lifecycle:next_error(X)")
        next(query)
        self.assert_error(lambda: next(query), "janus lifecycle injected error")
        self.assertEqual(list(query), [])
        self.assertEqual(self.resources.retained(), 0)
        self.recover()

if __name__ == "__main__":
    if len(sys.argv) == 2:
        unittest.main(defaultTest="JanusLifecycleTests." + sys.argv[1], argv=[sys.argv[0]],
                      verbosity=2)
    else:
        failed = []
        for case in unittest.defaultTestLoader.getTestCaseNames(JanusLifecycleTests):
            try:
                result = subprocess.run([sys.executable, str(Path(__file__).resolve()), case],
                                        cwd=Path(__file__).resolve().parent, timeout=60)
                if result.returncode:
                    failed.append(case)
            except subprocess.TimeoutExpired:
                failed.append(case + " (timeout)")
        print("Janus lifecycle failures:", failed, flush=True)
        sys.exit(bool(failed))
