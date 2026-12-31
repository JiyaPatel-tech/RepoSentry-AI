from app.services.call_graph_extractor import (
    extract_function_calls,
    extract_function_calls_with_status,
)

def test_extracts_direct_function_calls():
    source = """
def process():
    load_data()
    validate_data()
"""
    calls = extract_function_calls(source)

    assert [(c.caller_name, c.callee_name) for c in calls] == [
        ("process", "load_data"),
        ("process", "validate_data"),
    ]


def test_extracts_class_method_calls():
    source = """
class Service:
    def save(self):
        self.connect()
        write_data()
"""
    calls = extract_function_calls(source)

    assert [(c.caller_name, c.callee_name) for c in calls] == [
        ("Service.save", "self.connect"),
        ("Service.save", "write_data"),
    ]


def test_extracts_nested_function_calls():
    source = """
def outer():
    def inner():
        calculate()
    inner()
"""
    calls = extract_function_calls(source)

    assert [(c.caller_name, c.callee_name) for c in calls] == [
        ("outer.inner", "calculate"),
        ("outer", "inner"),
    ]


def test_invalid_python_returns_empty_list():
    assert extract_function_calls("def broken(:") == []


def test_calls_outside_functions_are_ignored():
    source = """
initialize()

def process():
    execute()
"""
    calls = extract_function_calls(source)

    assert [(c.caller_name, c.callee_name) for c in calls] == [
        ("process", "execute"),
    ]


def test_extracts_calls_from_async_functions():
    source = """
async def fetch_data():
    await make_request()
"""
    calls = extract_function_calls(source)

    assert [(c.caller_name, c.callee_name) for c in calls] == [
        ("fetch_data", "make_request"),
    ]


def test_extracts_calls_from_nested_classes():
    source = """
class Outer:
    class Inner:
        def execute(self):
            run_task()
"""
    calls = extract_function_calls(source)

    assert [(c.caller_name, c.callee_name) for c in calls] == [
        ("Outer.Inner.execute", "run_task"),
    ]
def test_valid_python_without_calls_reports_success():
    calls, success = extract_function_calls_with_status(
        "def process():\n    return True\n"
    )

    assert success is True
    assert calls == []


def test_invalid_python_reports_failure():
    calls, success = extract_function_calls_with_status(
        "def broken(:"
    )

    assert success is False
    assert calls == []