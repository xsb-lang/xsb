"""Resources used to detect traceback retention across the Janus boundary."""
import gc
import weakref

references = []
active = set()
serial = 0

class Resource:
    pass

def fail():
    resource = Resource()
    references.append(weakref.ref(resource))
    raise ValueError("janus lifecycle injected error: 100%")

def retained():
    gc.collect()
    return sum(reference() is not None for reference in references)

def acquire():
    global serial
    serial += 1
    active.add(serial)
    return serial

def release(token):
    active.remove(token)
    return True


def identity():
    import sys
    return [id(active), id(sys.modules)]


# Measure in the interpreter that actually receives XSB callbacks.
lookup_names = []
control_name = ["".join(("janus_lifecycle", "_probe"))]


def install_name_probe():
    import builtins
    import sys

    class ModuleKey(str):
        __hash__ = str.__hash__

        def __eq__(self, value):
            equal = str.__eq__(self, value)
            if equal is True and value is not self:
                lookup_names[:] = [value]
            return equal

    key = ModuleKey(control_name[0])
    if key in sys.modules:
        raise RuntimeError("Janus test module name already in use")
    sys.modules[key] = builtins
    return 1


def name_delta():
    import sys
    if lookup_names != control_name or lookup_names[0] is control_name[0]:
        raise RuntimeError("Did not capture a fresh module lookup name")
    delta = sys.getrefcount(lookup_names[0]) - sys.getrefcount(control_name[0])
    lookup_names.clear()
    return delta


def remove_name_probe():
    import sys
    del sys.modules[control_name[0]]
    lookup_names.clear()
    return 1
