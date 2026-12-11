# Paper implementation:
# Yamamoto & Fujiwara, "A New Finite Automata Construction Using a Prefix
# and a Suffix of Regular Expressions", IEICE Trans. Inf. & Syst., 2021.
#
# Supported RE syntax:
#   +  union, implicit concatenation, * Kleene star, ( ), ε, ∅
# Any other single character is treated as an alphabet symbol.

from collections import deque

EPS = "ε"
EMPTY = "∅"


# ---------- Regular-expression parser (AST) ----------

def make(op, *args):
    if op in ("+", "."):
        flat = []
        for x in args:
            flat.extend(x[1:] if x[0] == op else [x])
        if op == "+":
            flat = list(dict.fromkeys(flat))
            if not flat:
                return (EMPTY,)
            if len(flat) == 1:
                return flat[0]
        else:
            if any(x == (EMPTY,) for x in flat):
                return (EMPTY,)
            flat = [x for x in flat if x != (EPS,)]
            if not flat:
                return (EPS,)
            if len(flat) == 1:
                return flat[0]
        return (op, *flat)

    if op == "*":
        x = args[0]
        if x in ((EMPTY,), (EPS,)):
            return (EPS,)
        if x[0] == "*":
            return x
        return ("*", x)

    return (op, *args)


def tokenize(s):
    return [c for c in s if not c.isspace()]


def parse_regex(s):
    t = tokenize(s)
    pos = 0

    def atom():
        nonlocal pos
        if pos >= len(t):
            raise ValueError("Unexpected end of expression")
        c = t[pos]
        if c == "(":
            pos += 1
            x = union()
            if pos >= len(t) or t[pos] != ")":
                raise ValueError("Missing ')'")
            pos += 1
            return x
        if c in ("+", "*", ")"):
            raise ValueError("Unexpected operator: " + c)
        pos += 1
        if c == EPS:
            return (EPS,)
        if c == EMPTY:
            return (EMPTY,)
        return ("sym", c)

    def repeat():
        nonlocal pos
        x = atom()
        while pos < len(t) and t[pos] == "*":
            pos += 1
            x = make("*", x)
        return x

    def concat():
        nonlocal pos
        parts = []
        while pos < len(t) and t[pos] not in ("+", ")"):
            parts.append(repeat())
        if not parts:
            raise ValueError("Missing expression")
        return make(".", *parts)

    def union():
        nonlocal pos
        parts = [concat()]
        while pos < len(t) and t[pos] == "+":
            pos += 1
            parts.append(concat())
        return make("+", *parts)

    result = union()
    if pos != len(t):
        raise ValueError("Unexpected character: " + t[pos])
    return result


def show(x):
    op = x[0]
    if op == "sym":
        return x[1]
    if op in (EPS, EMPTY):
        return op
    if op == "*":
        inner = show(x[1])
        if x[1][0] in ("+", "."):
            inner = "(" + inner + ")"
        return inner + "*"
    if op == ".":
        out = ""
        for part in x[1:]:
            z = show(part)
            if part[0] == "+":
                z = "(" + z + ")"
            out += z
        return out
    if op == "+":
        return "+".join(show(part) for part in x[1:])
    return str(x)


# ---------- Thompson NFA with prefix/suffix labels ----------

class Automaton:
    def __init__(self):
        self.states = set()
        self.edges = []             # (source, symbol, destination)
        self.prefix = {}
        self.suffix = {}
        self.start = None
        self.final = None
        self.alphabet = set()

    def state(self, pre, suf):
        q = len(self.states)
        self.states.add(q)
        self.prefix[q] = pre
        self.suffix[q] = suf
        return q

    def edge(self, p, symbol, q):
        self.edges.append((p, symbol, q))
        if symbol != EPS:
            self.alphabet.add(symbol)


# ---------- Correct prefix/suffix labeling for concatenation ----------
# The builder above creates the Thompson structure. This second recursive
# pass rebuilds it with exact labels in one traversal.

def build_labeled(ast):
    n = Automaton()

    def rec(x):
        op = x[0]
        if op == "sym":
            p, q = n.state((EPS,), x), n.state(x, (EPS,))
            n.edge(p, x[1], q)
            return p, q, {p, q}
        if op == EPS:
            p, q = n.state((EPS,), (EPS,)), n.state((EPS,), (EPS,))
            n.edge(p, EPS, q)
            return p, q, {p, q}
        if op == EMPTY:
            p = n.state((EPS,), (EMPTY,))
            q = n.state((EMPTY,), (EPS,))
            return p, q, {p, q}
        if op == "+":
            bs = [rec(y) for y in x[1:]]
            p = n.state((EPS,), make("+", *(n.suffix[s] for s, _, _ in bs)))
            q = n.state(make("+", *(n.prefix[e] for _, e, _ in bs)), (EPS,))
            states = {p, q}
            for s, e, part in bs:
                n.edge(p, EPS, s); n.edge(e, EPS, q)
                states.update(part)
            return p, q, states
        if op == ".":
            bs = [rec(y) for y in x[1:]]
            for (_, e, _), (s, _, _) in zip(bs, bs[1:]):
                n.edge(e, EPS, s)
            for i, (_, _, part) in enumerate(bs):
                before = make(".", *x[1:i+1]) if i else (EPS,)
                after = make(".", *x[i+2:]) if i < len(bs)-1 else (EPS,)
                for q in part:
                    n.prefix[q] = make(".", before, n.prefix[q])
                    n.suffix[q] = make(".", n.suffix[q], after)
            states = set().union(*(part for _, _, part in bs))
            return bs[0][0], bs[-1][1], states
        if op == "*":
            s1, e1, child = rec(x[1])
            p = n.state((EPS,), make("*", x[1]))
            q = n.state(make("*", x[1]), (EPS,))
            n.edge(p, EPS, s1); n.edge(p, EPS, q)
            n.edge(e1, EPS, s1); n.edge(e1, EPS, q)
            for z in child:
                n.prefix[z] = make(".", make("*", x[1]), n.prefix[z])
                n.suffix[z] = make(".", n.suffix[z], make("*", x[1]))
            return p, q, child | {p, q}
        raise ValueError("Unsupported expression")

    n.start, n.final, _ = rec(ast)
    return n


# ---------- Quotient construction from the paper ----------

def epsilon_closure(nfa, states):
    result = set(states)
    changed = True
    while changed:
        changed = False
        for p, a, q in nfa.edges:
            if a == EPS and p in result and q not in result:
                result.add(q)
                changed = True
    return frozenset(result)


def move_symbol(nfa, states, symbol):
    before = epsilon_closure(nfa, states)
    reached = {q for p, a, q in nfa.edges if p in before and a == symbol}
    return epsilon_closure(nfa, reached)


def symbol_states(nfa):
    incoming = {q: [] for q in nfa.states}
    for p, a, q in nfa.edges:
        incoming[q].append(a)
    # A sym-state has only symbol-labelled incoming edges.
    return {q for q in nfa.states
            if incoming[q] and all(a != EPS for a in incoming[q])}


def quotient(nfa, label_name):
    chosen = symbol_states(nfa) | {nfa.start}
    labels = nfa.prefix if label_name == "prefix" else nfa.suffix

    groups = {}
    for q in sorted(chosen):
        groups.setdefault(labels[q], []).append(q)

    classes = list(groups.values())
    state_of = {q: i for i, group in enumerate(classes) for q in group}
    start = state_of[nfa.start]
    finals = set()

    for i, group in enumerate(classes):
        if any(nfa.final in epsilon_closure(nfa, {q}) for q in group):
            finals.add(i)

    alphabet = sorted(nfa.alphabet)
    trans = {i: {a: set() for a in alphabet} for i in range(len(classes))}
    for i, group in enumerate(classes):
        for q in group:
            for a in alphabet:
                reached = move_symbol(nfa, {q}, a)
                for target in reached:
                    if target in state_of:
                        trans[i][a].add(state_of[target])

    return {
        "name": "PreEA" if label_name == "prefix" else "SufEA",
        "classes": classes, "labels": [labels[g[0]] for g in classes],
        "start": start, "finals": finals, "trans": trans,
        "alphabet": alphabet
    }


def unified(pre, suf):
    # The paper first chooses the smaller quotient, then joins only its
    # singleton classes that have equal labels from the other labeling.
    base, other = (pre, suf) if len(pre["classes"]) <= len(suf["classes"]) else (suf, pre)
    # Each base state that is a singleton corresponds to one original state.
    # The opposite label is recovered from the other quotient's state class.
    other_state_for_original = {}
    for j, group in enumerate(other["classes"]):
        for q in group:
            other_state_for_original[q] = j

    merge_key = []
    for group in base["classes"]:
        if len(group) == 1:
            merge_key.append(("simple", other_state_for_original[group[0]]))
        else:
            merge_key.append(("non-simple", len(merge_key)))

    key_to_new = {}
    old_to_new = {}
    new_classes = []
    for i, key in enumerate(merge_key):
        if key not in key_to_new:
            key_to_new[key] = len(new_classes)
            new_classes.append([])
        old_to_new[i] = key_to_new[key]
        new_classes[key_to_new[key]].extend(base["classes"][i])

    trans = {}
    for old, new in old_to_new.items():
        trans.setdefault(new, {a: set() for a in base["alphabet"]})
        for a, targets in base["trans"][old].items():
            trans[new][a].update(old_to_new[t] for t in targets)

    finals = {old_to_new[i] for i in base["finals"]}
    return {
        "name": "UniEA", "classes": new_classes,
        "labels": [None] * len(new_classes),
        "start": old_to_new[base["start"]], "finals": finals,
        "trans": trans, "alphabet": base["alphabet"]
    }


def further_reduce(aut):
    # Definition 2: same final/non-final status and identical target sets
    # for every alphabet symbol. Repeat because a merge changes target IDs.
    classes = [[i] for i in range(len(aut["classes"]))]
    while True:
        owner = {q: i for i, group in enumerate(classes) for q in group}
        signatures = {}
        for i, group in enumerate(classes):
            old = group[0]
            sig = (old in aut["finals"],
                   tuple(tuple(sorted({owner[t] for t in aut["trans"][old][a]}))
                         for a in aut["alphabet"]))
            signatures.setdefault(sig, []).append(i)
        new_classes = []
        for same in signatures.values():
            merged = []
            for i in same:
                merged.extend(classes[i])
            new_classes.append(merged)
        if len(new_classes) == len(classes):
            break
        classes = new_classes

    old_to_new = {q: i for i, group in enumerate(classes) for q in group}
    trans = {i: {a: set() for a in aut["alphabet"]} for i in range(len(classes))}
    for old, new in old_to_new.items():
        for a, targets in aut["trans"][old].items():
            trans[new][a].update(old_to_new[t] for t in targets)
    finals = {old_to_new[q] for q in aut["finals"]}
    return {
        "name": "Reduced UniEA", "classes": classes,
        "labels": [None] * len(classes),
        "start": old_to_new[aut["start"]], "finals": finals,
        "trans": trans, "alphabet": aut["alphabet"]
    }


# ---------- Exact language-equivalence test (subset-product BFS) ----------

def equivalent(a, b):
    alphabet = sorted(a.alphabet | set(b["alphabet"]))
    start1 = epsilon_closure(a, {a.start})
    start2 = frozenset({b["start"]})
    queue = deque([(start1, start2)])
    seen = {(start1, start2)}

    while queue:
        x, y = queue.popleft()
        accept1 = a.final in x
        accept2 = bool(set(y) & b["finals"])
        if accept1 != accept2:
            return False
        for c in alphabet:
            nx = move_symbol(a, x, c)
            ny = set()
            for q in y:
                ny.update(b["trans"].get(q, {}).get(c, set()))
            pair = (nx, frozenset(ny))
            if pair not in seen:
                seen.add(pair)
                queue.append(pair)
    return True


def print_automaton(aut):
    print(f"\n--- {aut['name']} ---")
    print("States:", len(aut["classes"]))
    print("Start state: q" + str(aut["start"]))
    print("Final states:", sorted("q" + str(x) for x in aut["finals"]))
    print("Transitions:")
    count = 0
    for p in sorted(aut["trans"]):
        for a in aut["alphabet"]:
            for q in sorted(aut["trans"][p][a]):
                print(f"  q{p} --{a}--> q{q}")
                count += 1
    print("Transition count:", count)
    print("Epsilon transitions: 0")


def main():
    print("=" * 58)
    print(" REGULAR EXPRESSION TO EPSILON-FREE NFA CONSTRUCTION")
    print("=" * 58)
    print("Operators: + (union), concatenation, * (Kleene star)")
    print("Also supported: parentheses, ε, ∅")
    expression = input("\nEnter Regular Expression: ").strip()

    try:
        ast = parse_regex(expression)
        original = build_labeled(ast)
        pre = quotient(original, "prefix")
        suf = quotient(original, "suffix")
        uni = unified(pre, suf)
        reduced = further_reduce(uni)

        print("\nParsed expression:", show(ast))
        print("Original Thompson NFA states:", len(original.states))
        print("Original Thompson NFA transitions:", len(original.edges))
        print_automaton(pre)
        print_automaton(suf)
        print_automaton(uni)
        print_automaton(reduced)

        print("\n--- Exact language-equivalence verification ---")
        for result in (pre, suf, uni, reduced):
            print(f"Thompson NFA == {result['name']}:",
                  "PASS" if equivalent(original, result) else "FAIL")

        print("\n--- Test input strings ---")
        while True:
            word = input("Enter a string (or 'quit'): ")
            if word.lower() == "quit":
                break
            current = {reduced["start"]}
            for ch in word:
                nxt = set()
                for state in current:
                    nxt.update(reduced["trans"][state].get(ch, set()))
                current = nxt
            accepted = bool(current & reduced["finals"])
            print("ACCEPTED" if accepted else "REJECTED")

    except ValueError as error:
        print("Input error:", error)


if __name__ == "__main__":
    main()
