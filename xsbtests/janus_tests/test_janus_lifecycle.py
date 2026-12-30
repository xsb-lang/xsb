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

    def check_answer_list(self, row, key, expected):
        item = row.pop(key)
        self.assertIs(type(item), list)
        self.assertEqual(item, expected)
        control = list(expected)
        self.recover()
        gc.collect()
        self.assertEqual(sys.getrefcount(item), sys.getrefcount(control))

    def check_named_answer(self, row, expected):
        self.assertEqual(row, {"Answer": expected, "truth": True})
        # Compare distinct equal strings. Single-character keys can be cached.
        key = next(k for k in row if k == "Answer")
        control = key.encode().decode()
        self.assertIsNot(key, control)
        self.check_answer_list(row, "Answer", expected)
        self.assertEqual(sys.getrefcount(key), sys.getrefcount(control))

    def test_named_once_ownership(self):
        row = self.janus.query_once("Answer=[3,1,3]")
        self.check_named_answer(row, [3, 1, 3])
        self.assertEqual(self.janus.query_once("S=[]", truth_vals=self.janus.NO_TRUTHVALS),
                         {"S": []})

    def test_named_iterator_ownership(self):
        query = self.janus.query("(Answer=[3,1,3];Answer=[2,4];Answer=[5])")
        first = next(query)
        second = next(query)
        query.close()
        self.check_named_answer(first, [3, 1, 3])
        self.check_named_answer(second, [2, 4])

    def test_apply_iterator_ownership(self):
        self.janus.consult("positional_test", """
            row_for(key,[3,1,3]).
            row_for(key,[2,4]).
            row_for(key,[5]).
        """)
        query = self.janus.apply("usermod", "row_for", "key")
        first = next(query)
        second = next(query)
        query.close()
        for row, expected in ((first, [3, 1, 3]), (second, [2, 4])):
            self.assertEqual(list(row), ["truth", "return"])
            self.assertIs(row["truth"], True)
            self.check_answer_list(row, "return", expected)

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
