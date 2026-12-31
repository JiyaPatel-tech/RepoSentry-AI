
import ast
from dataclasses import dataclass


@dataclass(frozen=True)
class FunctionCall:
    caller_name: str
    callee_name: str
    line_number: int


def extract_function_calls_with_status(
    source_code: str,
) -> tuple[list[FunctionCall], bool]:
    """
    Extract function calls and indicate whether Python parsing succeeded.

    Returns:
        (calls, True): Successfully parsed source.
        ([], False): Invalid Python syntax.
    """
    try:
        ast.parse(source_code)
    except SyntaxError:
        return [], False

    return extract_function_calls(source_code), True


def extract_function_calls(source_code: str) -> list[FunctionCall]:
    """Extract direct function and method calls from Python source."""
    try:
        tree = ast.parse(source_code)
    except SyntaxError:
        return []

    calls: list[FunctionCall] = []

    class CallVisitor(ast.NodeVisitor):
        def __init__(self):
            self.scope: list[str] = []
            self.function_stack: list[str] = []

        def visit_ClassDef(self, node: ast.ClassDef):
            self.scope.append(node.name)
            self.generic_visit(node)
            self.scope.pop()

        def visit_FunctionDef(self, node: ast.FunctionDef):
            self._visit_function(node)

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
            self._visit_function(node)

        def _visit_function(self, node):
            qualified_name = ".".join(self.scope + [node.name])
            self.function_stack.append(qualified_name)
            self.scope.append(node.name)
            self.generic_visit(node)
            self.scope.pop()
            self.function_stack.pop()

        def visit_Call(self, node: ast.Call):
            if self.function_stack:
                try:
                    callee_name = ast.unparse(node.func)
                except Exception:
                    callee_name = None

                if callee_name:
                    calls.append(
                        FunctionCall(
                            caller_name=self.function_stack[-1],
                            callee_name=callee_name,
                            line_number=node.lineno,
                        )
                    )

            self.generic_visit(node)

    CallVisitor().visit(tree)
    return calls
