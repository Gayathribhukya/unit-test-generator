"""Extract a 'spec' (signatures + docstrings, NO function bodies) from source code.

Why: if the model can read the implementation, it tends to copy the code's actual
behavior into its expected values, even when that contradicts the docstring.
Showing only the documented contract forces expected values to come from intent.
"""
import ast
import copy
from dataclasses import dataclass, field
from typing import List


@dataclass
class Spec:
    text: str
    documented: List[str] = field(default_factory=list)
    undocumented: List[str] = field(default_factory=list)


def _stub(node):
    """Copy a function node but replace its body with docstring + '...'."""
    new = copy.deepcopy(node)
    doc = ast.get_docstring(node, clean=False)
    body = []
    if doc is not None:
        body.append(ast.Expr(value=ast.Constant(value=doc)))
    body.append(ast.Expr(value=ast.Constant(value=Ellipsis)))
    new.body = body
    return new


def extract_spec(source: str) -> Spec:
    tree = ast.parse(source)
    parts, documented, undocumented = [], [], []

    module_doc = ast.get_docstring(tree)
    if module_doc:
        parts.append(f'"""{module_doc}"""')

    def handle_function(node, prefix=""):
        if node.name.startswith("_"):
            return None
        name = prefix + node.name
        (documented if ast.get_docstring(node) else undocumented).append(name)
        return ast.unparse(_stub(node))

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            s = handle_function(node)
            if s:
                parts.append(s)
        elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            cls = copy.deepcopy(node)
            doc = ast.get_docstring(node, clean=False)
            body = [ast.Expr(value=ast.Constant(value=doc))] if doc else []
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if item.name.startswith("_") and item.name != "__init__":
                        continue
                    name = f"{node.name}.{item.name}"
                    (documented if ast.get_docstring(item) else undocumented).append(name)
                    body.append(_stub(item))
            cls.body = body or [ast.Expr(value=ast.Constant(value=Ellipsis))]
            cls.decorator_list = copy.deepcopy(node.decorator_list)
            parts.append(ast.unparse(cls))

    return Spec(text="\n\n".join(parts), documented=documented, undocumented=undocumented)
