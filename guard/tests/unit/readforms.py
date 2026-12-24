"""What rule code may do without being asked. Everything else is "special" and must stand in read_forms.json.

Allow-only: a kind of statement, a function or a comparison that is not on the short lists below is special,
also one that nobody thought of. The code outside functions is read too."""
from __future__ import annotations

import ast
import re
from collections import Counter

# these read what they are given to its end, or do not touch text at all
CALLS = set("""add append extend update join lower upper strip translate isalnum isalpha isascii isprintable isspace
isupper islower startswith endswith sub finditer findall fullmatch match search escape group start end span
ord chr len set list dict tuple frozenset sorted sum any all str int float bool bytes isinstance enumerate get
items values keys setdefault count reversed max abs field normalize category combining is_normalized name
fromkeys check every rule look isdigit istitle rstrip lstrip compile log2 monotonic
fold_confusables strip_marks collapse_ws split_url fromhex shown cut encode decode replace split splitlines maketrans round""".split())
NODES = set("""arguments arg Expr Constant Name Load Store Assign AnnAssign AugAssign Attribute Call keyword
Return If For IfExp BoolOp And Or UnaryOp Not USub BinOp Add Sub Mult Mod BitOr BitAnd BitXor Div FloorDiv Pow
Compare Eq NotEq In NotIn Is IsNot List Tuple Dict Set Subscript ListComp SetComp DictComp GeneratorExp
comprehension JoinedStr FormattedValue Lambda Continue Pass Import ImportFrom alias Global Nonlocal Starred
FunctionDef ClassDef Module Del Delete""".split())
MOST_ARGS = {"sub": 2, "split": 1, "replace": 2, "splitlines": 0}      # one more would be "at most so many"
_BOUND = re.compile(r"\{\d*,\d+\}")


def forms(source: str) -> dict:
    """{function: Counter of special forms}; "" = outside functions."""
    out: dict = {}

    def special(fn, node, what=None):
        out.setdefault(fn, Counter())[(what or ast.unparse(node)).replace("\n", " ")] += 1

    def walk(node, fn, loop):
        for c in ast.iter_child_nodes(node):
            kind, inner, here = type(c).__name__, loop, fn
            if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef)):
                here, inner = (f"{fn}.{c.name}" if fn else c.name), False
            elif isinstance(c, (ast.For, ast.While)):
                inner = True
            if isinstance(c, ast.Slice):
                if ast.unparse(c) != "::-1":
                    special(fn, node)
            elif isinstance(c, ast.Return) and loop:
                special(fn, c, "in a loop: " + ast.unparse(c))
            elif isinstance(c, ast.Compare):
                if any(type(o).__name__ not in NODES for o in c.ops):
                    special(fn, c)
            elif isinstance(c, ast.Call):
                f = c.func
                name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else "?"
                most = MOST_ARGS.get(name, 99) + (name == "sub" and ast.unparse(f) == "re.sub")   # its pattern comes first
                if name not in CALLS or len(c.args) > most or \
                        (name in MOST_ARGS and any(k.arg in ("count", "maxsplit", None) for k in c.keywords)):
                    special(fn, c, "call: " + (name if name not in MOST_ARGS else ast.unparse(c)))
            elif isinstance(c, ast.While):
                special(fn, c, "while " + ast.unparse(c.test))
            elif isinstance(c, ast.Constant) and fn and isinstance(c.value, str) and _BOUND.search(c.value):
                special(fn, c)
            elif isinstance(c, (ast.expr, ast.stmt)) and kind not in NODES:
                special(fn, c, kind)
            walk(c, here, inner)
    walk(ast.parse(source), "", False)
    return out
