# Janus: exception handling and query cleanup

This note describes the Janus fixes tested on November 13, 2026, their effect
on applications, and the tests used to check them. The changes address two
problems: errors crossing the Python–Prolog boundary were not always reported
correctly, and ending a Python iteration did not reliably close its Prolog
query and release resources.

## What was wrong

A Python exception raised during a call from Prolog could appear to the Python
caller as an ordinary failed query. In other cases, an exception from Prolog
was obscured by a Python `SystemError`. The latter happened because the C
extension set a Python exception but returned a normal Python value, violating
Python's C API rules.

There was also a resource-retention problem. A Python exception holds a
traceback, and that traceback can keep the failing function's local variables
alive. Janus did not release all of these references before transferring
control to XSB's exception handler. Consequently, even an exception caught in
Prolog could keep Python objects and their resources alive afterward.

Query cleanup had a separate set of problems. The Python objects returned by
`query()` and `apply()` had `close()` methods that did not actually close the
Prolog query. Discarding an iterator did not reliably run Prolog cleanup either.
There was no reliable way to tell whether an iterator still referred to the
currently open query. For example, after `close_query()` closed one query and
a new query was opened, the old iterator could still attempt to operate on
the new query.

## Behavior after the changes

### Exceptions and compatibility

An uncaught error from Prolog, including an error originating in a Python
callback, raises a Python `Exception` in the calling Python code. Ordinary
Prolog failure remains a failure result. After an error is handled, Janus
must remain usable for subsequent queries.

Python exceptions remain catchable in Prolog using the same term structure:

```prolog
error(python_error(Type, Value), Context)
```

**The meaning of `Value` has changed.** It now contains a copied textual
description of the exception, rather than a `pyObj` handle to the Python
exception object. Code that previously used `py_dot` or `py_free` on this
field must instead use the description. The exception type and formatted
traceback information remain available in `Type` and `Context`.

Copying the description allows Janus to release the exception and its
traceback before transferring control to Prolog. Keeping the exception object
would keep its traceback and local variables alive; releasing it while leaving
a `pyObj` handle in the error term would leave an invalid reference.

### Named answers

`query_once()` and `query()` release temporary references to each key and
value after inserting them into the answer dictionary. A failed conversion
discards the partial row. Closing the query preserves the conversion error.
The tests compare reference counts after removing a binding from the row.

### Positional answers

`apply()` keeps the returned object in the row under `return` and releases
its temporary reference. Both the first and later answers must contain a
complete row. An earlier row remains valid after advancing the iterator.

### Closing a query

An iterator returned by `query()` or `apply()` now closes its Prolog query
when `close()` is called. This runs the associated Prolog cleanup. Calling
`close()` again is harmless, and further iteration produces no answers.
Closing an iterator before its first answer is requested does not execute
the goal.

Discarding an iterator also attempts cleanup. Applications should call
`close()` explicitly when stopping before all answers have been consumed,
so that resource release does not depend on when Python destroys the object.

Only one iterator query may be open at a time. Attempting to start another
raises an error. If `close_query()` closes a query, its old iterator cannot
resume or close a query opened afterward. Janus tracks which native query
belongs to each iterator to enforce this rule.

The two existing ways to request an answer retain their different conventions:

| Interface | Successful answer | End of answers |
| --- | --- | --- |
| Explicit `q.next()` on a `query()` object | Binding dictionary, without a `truth` entry | Returns `None` |
| Python iteration: `next(q)` or `for ... in q` | Answer using the configured truth-value representation | Raises `StopIteration`, ending the loop |

### Other corrections

The changes also correct conversion of Prolog's empty list to Python `[]`
in cases where it had become the string `'[]'`, and remove an unintended
startup message that printed the Python library path. Existing expected test
outputs were preserved.

## What the tests check

The new suite contains 16 tests covering exception reporting, release of
objects held by tracebacks, explicit and automatic query cleanup, exhaustion,
rejection of overlapping iterator queries, and use of old iterators after
`close_query()`. It also checks the legacy `q.next()` result format, empty-list
conversion, and that Python callbacks use the same interpreter as the caller.
Most cases finish by running another query to check that Janus remains usable.

The cleanup tests use Prolog `call_cleanup/2` and Python resource counters.
The exception tests use weak references to detect Python objects that remain
alive after their exception has been caught. Each case runs in a separate
Python process with a 60-second timeout, so a failure cannot contaminate the
next case.

## Running the tests

Use a checkout containing the fixes and the new test files. From its repository
root, change to `xsbtests/janus_tests` and use the Python configured for that
XSB installation:

```sh
cd xsbtests/janus_tests
python test_janus_lifecycle.py
```

To run one case:

```sh
python test_janus_lifecycle.py test_callback_exception
```

The shell runner `test_janus_py.sh` also invokes this suite, so the default XSB
testsuite includes all 16 lifecycle cases. From `xsbtests`, run just the Janus
group with:

```sh
bash ./testsuite.sh -only janus_tests /absolute/path/to/XSB
```

A lifecycle failure prints an `Error:` marker that the outer testsuite reports
as a failure. For a portable runner that checks both the existing expected-output
tests and the new cases:

```sh
python run_janus_tests.py /absolute/path/to/XSB/bin/xsb
```

The portable runner compares output with the existing `*_old` files, ignoring
whitespace within each line, and returns a nonzero status on failure. It uses
separate processes, timeouts, and closed standard input; it does not regenerate
the expected outputs.

Use the configured Janus activation environment on Unix. The existing Prolog
tests require NumPy, which must also be visible to the embedded Python
interpreter; this may require setting `PYTHONPATH`. Check that the installed
Python extension and the Prolog-side Janus library both come from the build
being tested.

The Prolog error formatter changed as well as the Janus C code. Rebuild
`error_handler.P` if starting from older bootstrap bytecode. The corresponding
tracked `error_handler.xwam` was refreshed with these fixes, because installations
that copy core bytecode before building optional packages otherwise retain the
old formatter.

## Recorded results: November 13, 2026

Before the fixes, nine of the ten cases in the initial suite failed; only
normal exhaustion passed. That baseline used commit
`ca3f5622355620910e4e8cb53b6895354f19f3de`, Linux x86-64, CPython 3.12.16,
an Autoconf build, and the generated Janus 0.1 wheel. Six further cases were
added during the work, bringing the final suite to 16.

After the fixes, all 16 new cases and all 13 existing expected-output cases
passed on each configuration below. The existing cases comprise two Prolog
suites, four large-return garbage-collection configurations, and seven Python
suites. No `*_old` file was changed. Linux also passed the complete original
`test.sh` runner, including its benchmark programs.

| Platform | Build and Python version | Recorded result |
| --- | --- | --- |
| Linux x86-64, WSL2, glibc 2.39 | Autoconf/GCC; CPython 3.12.16 | All 16 new and 13 existing cases passed |
| Windows x64 | NMAKE/MSVC 18; CPython 3.12.10 | All 16 new and 13 existing cases passed |
| macOS ARM64, Darwin 25.6 | Autoconf/Clang; framework CPython 3.9.6 | All 16 new and 13 existing cases passed |

These results apply to the listed builds. They do not establish support for
concurrent calls, free-threaded Python, other interpreter versions, or portable
binary wheels. The platform-specific adjustments below also limit what can
be concluded about installation through the standard build scripts.

### Platform-specific build notes

On Windows, XSB and `gpp` were built from an isolated source archive using
the NMAKE settings in `makexsb64.bat`. A quoting problem with `Program Files`
paths prevented the usual runtime compilation of Janus, so its C code was
built directly with MSVC against `xsb.lib` and `python312.lib`. The foreign
predicate registration `.xwam` was generated before linking the DLL. The test
environment used `os.add_dll_directory` for XSB's binary directory,
`PYTHON_LIBRARY` for the import library, and the compiler and Python directories
on `PATH`. Both the extension in the source tree and the installed wheel were
rebuilt. The results therefore validate those builds, but do not demonstrate
that the normal Windows installation procedure works without adjustment.

On macOS, the successful build used the Command Line Tools framework Python.
Its Python configuration contained obsolete `/Applications/Xcode.app` paths;
the generated local build settings were corrected to use
`/Library/Developer/CommandLineTools`. The Janus library was linked against
that framework's headers and Python library, with a matching runtime search
path. These machine-specific settings were not committed.

A separate macOS attempt with a managed, statically linked CPython 3.12.15
loaded a second Python runtime. That configuration did not pass validation
and needs further linking and packaging work. The interpreter-identity test
checks for this problem.

### Historical logs

The original record identifies these logs under `out/` in the development
checkout: `lifecycle-before.log`, `lifecycle-fixed.log`, `legacy-final.log`,
`portable-suite-linux.log`, `windows-baseline-comps.txt`, and
`windows-legacy-verified.log`. The macOS test checkout used
`out/portable-suite-macos.log` and separate build logs. These files and the
isolated test environments were not committed and may not accompany a copy
of this document. The results above are historical; editing this note does
not constitute a new test run.
