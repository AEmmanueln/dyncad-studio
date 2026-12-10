"""Undefined-name test: walk every function in the workbench and check that
every name it reads is actually defined somewhere it can see.

Run from the repository root:  python3 DynFrame/tests/test_names.py

This exists because of a real regression. Three Part wrappers -
_flat_face, _disc_solid and _place_disc - were deleted by an edit that
replaced a span of the file, and nothing noticed: the module still
imported, every command still registered, all three test suites still
passed, and the MANIFEST still matched git. The only way to find out was
for a user to tick 'generate geometry' on the spur gear command and get a
NameError.

Python cannot catch that at import time, because a name inside a function
body is only looked up when the function runs - and a command's Activated()
runs inside FreeCAD, where there is no test. So this does the lookup
statically: for every function it works out which names are bound locally
(arguments, assignments, imports, comprehension targets, except and with
targets, nested definitions), walks outward through the enclosing function
scopes, then the module scope, then the builtins, and complains about
anything left over.

It is a real scope walk rather than a grep because a grep cannot tell a
deleted helper from a local variable, and a check that cries wolf gets
switched off.
"""
import sys, os, ast, glob, builtins

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DF = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Every .py the workbench ships, found rather than listed. The list was
# hand-written and three engine modules - the cam, the key and the spline
# - were added to the workbench without being added to it, so the one
# check that would have caught an undefined name in them was not looking
# at them. A list that has to be edited when a file is added will one day
# not be.
MODULES = sorted(os.path.basename(f)
                 for f in glob.glob(os.path.join(DF, "*.py")))


def _target_names(node, out):
    """Every name a target expression binds: a, (a, b), [a, b], a.b (no),
    a[0] (no)."""
    if isinstance(node, ast.Name):
        out.add(node.id)
    elif isinstance(node, (ast.Tuple, ast.List)):
        for e in node.elts:
            _target_names(e, out)
    elif isinstance(node, ast.Starred):
        _target_names(node.value, out)
    # Attribute and Subscript targets bind nothing new


def _bound_in(node):
    """The names bound in one function's own scope - not its children's.

    Walks the body but does NOT descend into nested functions or classes,
    because those have scopes of their own; their NAMES are bound here
    though, which is what lets a helper defined inside a factory be used by
    its siblings."""
    out = set()
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                         ast.Lambda)):
        a = node.args
        for arg in (list(a.posonlyargs) + list(a.args) + list(a.kwonlyargs)):
            out.add(arg.arg)
        if a.vararg:
            out.add(a.vararg.arg)
        if a.kwarg:
            out.add(a.kwarg.arg)

    body = node.body if isinstance(node.body, list) else [node.body]
    stack = list(body)
    while stack:
        n = stack.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                          ast.ClassDef)):
            out.add(n.name)
            continue                      # its body is its own scope
        if isinstance(n, ast.Lambda):
            continue
        if isinstance(n, (ast.Assign,)):
            for t in n.targets:
                _target_names(t, out)
        elif isinstance(n, (ast.AugAssign, ast.AnnAssign)):
            _target_names(n.target, out)
        elif isinstance(n, (ast.For, ast.AsyncFor)):
            _target_names(n.target, out)
        elif isinstance(n, (ast.With, ast.AsyncWith)):
            for it in n.items:
                if it.optional_vars is not None:
                    _target_names(it.optional_vars, out)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for al in n.names:
                out.add((al.asname or al.name).split(".")[0])
        elif isinstance(n, ast.ExceptHandler):
            if n.name:
                out.add(n.name)
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            for nm in n.names:
                out.add(nm)
        elif isinstance(n, ast.NamedExpr):
            _target_names(n.target, out)
        elif isinstance(n, (ast.ListComp, ast.SetComp, ast.DictComp,
                            ast.GeneratorExp)):
            # a comprehension has its own scope, so its targets do NOT leak
            # out; its iterables are evaluated here though
            for g in n.generators:
                stack.append(g.iter)
            continue
        for ch in ast.iter_child_nodes(n):
            stack.append(ch)
    return out


def _comp_bound(node):
    """The targets a comprehension binds, which live only inside it."""
    out = set()
    for g in node.generators:
        _target_names(g.target, out)
    return out


def _loads(node):
    """Every name READ inside one scope, not descending into nested
    scopes."""
    out = []
    body = node.body if isinstance(node.body, list) else [node.body]
    stack = [(n, ()) for n in body]
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        # default values are evaluated in the ENCLOSING scope, so they are
        # not this function's reads; decorators likewise
        pass
    while stack:
        n, extra = stack.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                          ast.ClassDef, ast.Lambda)):
            continue
        if isinstance(n, (ast.ListComp, ast.SetComp, ast.DictComp,
                          ast.GeneratorExp)):
            # The generators bind PROGRESSIVELY: in
            #     [p[0] for c in cons for p in c]
            # the second generator's iterable is the first one's target. So
            # generator i's `iter` sees the targets of 0..i-1 and its `ifs`
            # see 0..i, while the first iter is evaluated in the enclosing
            # scope. Treating every iter as enclosing-scope-only reports
            # perfectly good code as broken, which is how a check earns
            # itself a place in the ignore list.
            seen = extra
            for g in n.generators:
                stack.append((g.iter, seen))
                tgt = set()
                _target_names(g.target, tgt)
                seen = seen + tuple(tgt)
                for c in g.ifs:
                    stack.append((c, seen))
            for f in ("elt", "key", "value"):
                if getattr(n, f, None) is not None:
                    stack.append((getattr(n, f), seen))
            continue
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
            out.append((n.id, n.lineno, extra))
        for ch in ast.iter_child_nodes(n):
            stack.append((ch, extra))
    return out


def _scopes(tree):
    """Every function scope in the tree, as (node, chain of enclosing
    function nodes)."""
    out = []
    stack = [(tree, ())]
    while stack:
        n, chain = stack.pop()
        for ch in ast.iter_child_nodes(n):
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out.append((ch, chain))
                stack.append((ch, chain + (ch,)))
            elif isinstance(ch, ast.ClassDef):
                # a class body does not form a closure for its methods, but
                # the methods are still nested inside the same functions
                stack.append((ch, chain))
            else:
                stack.append((ch, chain))
    return out


BUILTIN = set(dir(builtins)) | {"__name__", "__file__", "__doc__",
                                "__builtins__", "__class__", "__spec__",
                                "__loader__", "__package__"}

total_funcs = 0
total_names = 0
problems = []

for mod in MODULES:
    path = os.path.join(DF, mod)
    if not os.path.isfile(path):
        problems.append("%s: not found" % mod)
        continue
    src = open(path, encoding="utf-8").read()
    tree = ast.parse(src, mod)
    module_names = _bound_in(tree)
    for (fn, chain) in _scopes(tree):
        total_funcs += 1
        local = _bound_in(fn)
        enclosing = set()
        for anc in chain:
            enclosing |= _bound_in(anc)
        for (name, line, comp) in _loads(fn):
            total_names += 1
            if name in local or name in enclosing or name in module_names \
                    or name in BUILTIN or name in comp:
                continue
            problems.append("%s:%d  in %s():  %r is not defined anywhere "
                            "it can see" % (mod, line, fn.name, name))

    # module-level reads too: a name used at import time that is not there
    # is an immediate ImportError, but it is the same check and free
    top = [n for n in tree.body
           if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                                 ast.ClassDef))]
    stack = [(n, ()) for n in top]
    while stack:
        n, comp = stack.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                          ast.ClassDef, ast.Lambda)):
            continue
        if isinstance(n, (ast.ListComp, ast.SetComp, ast.DictComp,
                          ast.GeneratorExp)):
            seen = comp
            for g in n.generators:
                stack.append((g.iter, seen))
                tgt = set()
                _target_names(g.target, tgt)
                seen = seen + tuple(tgt)
                for c in g.ifs:
                    stack.append((c, seen))
            for f in ("elt", "key", "value"):
                if getattr(n, f, None) is not None:
                    stack.append((getattr(n, f), seen))
            continue
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
            total_names += 1
            if n.id not in module_names and n.id not in BUILTIN \
                    and n.id not in comp:
                problems.append("%s:%d  at module level:  %r is not defined"
                                % (mod, n.lineno, n.id))
        for ch in ast.iter_child_nodes(n):
            stack.append((ch, comp))

print("modules checked      : %s" % ", ".join(MODULES))
print("functions walked     : %d" % total_funcs)
print("name reads resolved  : %d" % total_names)

if problems:
    print("\n%d UNDEFINED NAME(S):" % len(problems))
    for p in problems:
        print("  " + p)
    raise SystemExit(1)

# and prove the check can actually fail, so a pass means something
_probe = ast.parse("def f():\n    return _gone_helper(1)\n", "<probe>")
_mod = _bound_in(_probe)
_fn = [n for n in _probe.body if isinstance(n, ast.FunctionDef)][0]
_bad = [nm for (nm, _l, _c) in _loads(_fn)
        if nm not in _bound_in(_fn) and nm not in _mod and nm not in BUILTIN]
assert _bad == ["_gone_helper"], _bad
# ... and that it does NOT fire on the things that look like it should
_ok = ast.parse(
    "import math\n"
    "TOP = 1\n"
    "def outer(a, *b, **k):\n"
    "    c = a + TOP\n"
    "    def inner():\n"
    "        return c + math.pi\n"
    "    with open('x') as fh:\n"
    "        d = fh.read()\n"
    "    try:\n"
    "        pass\n"
    "    except ValueError as e:\n"
    "        d = str(e)\n"
    "    return ([y for y in b if y], {z: 1 for z in k}, inner, c, d,\n"
    "            [q for g in b for q in g])\n",
    "<probe2>")
_mod2 = _bound_in(_ok)
_fn2 = [n for n in _ok.body if isinstance(n, ast.FunctionDef)][0]
_loc2 = _bound_in(_fn2)
_bad2 = [nm for (nm, _l, _c) in _loads(_fn2)
         if nm not in _loc2 and nm not in _mod2 and nm not in BUILTIN
         and nm not in _c]
assert _bad2 == [], _bad2
print("\nself-check           : the walk reports a deleted helper, and "
      "stays quiet on arguments, *args/**kwargs, closures, module globals, "
      "imports, with-targets, except-targets and comprehension variables, including the second generator of a nested one")
print("\nNAMES VERIFIED: every name read by every function in the workbench "
      "resolves to an argument, a local, a closure, a module-level "
      "definition, an import or a builtin")
