# Regular expressions to NFAs: prefix and suffix equation automata

CS311 term project, Phase 2. Eman Mohammed Nageeb Elmalt.

The paper:

> Hiroaki Yamamoto and Hiroshi Fujiwara, "A New Finite Automata Construction
> Using a Prefix and a Suffix of Regular Expressions", IEICE Transactions on
> Information and Systems, E104-D(3):381-388, March 2021.
> DOI: 10.1587/transinf.2020fcp0010

## What the program does

The program reads a regular expression and first builds the labelled Thompson
automaton for it, with a prefix label and a suffix label on every state. The
labels are computed while the automaton is built, not by searching the graph
afterwards. This automaton has epsilon transitions, as the Thompson
construction does.

From that automaton the program builds four epsilon-free automata:

1. The prefix equation automaton (PreEA). Keep the initial state and the states
   whose incoming transitions are all symbols, then merge the states that carry
   the same prefix label.
2. The suffix equation automaton (SufEA), the same with the suffix label. This
   is the automaton that the paper proves isomorphic to Antimirov's equation
   automaton.
3. The unified equation automaton (UniEA). Start from the smaller of the two
   and merge the one-state classes that share the other label. Section 6 of the
   paper adds one more merge on top of it.

The fourth is the same automaton after the Section 6 merge. All four are
epsilon-free.

After printing the automata, the program checks that each of the four accepts
exactly the same language as the Thompson automaton. The check is exact, not a
sample of words: it builds the product of the Thompson NFA and the automaton
being checked, explores every reachable pair of states, and compares acceptance
at each pair. A pair that disagrees means the two automata differ, so a PASS
means the two languages are the same. Finally the program lets you type words
and prints ACCEPTED or REJECTED on the reduced automaton.

## Files

`regular_expression_automata_paper.py` is the whole program: the parser, the labelled Thompson
automaton, the two quotients, the unified automaton, the Section 6 merge, the
equivalence check and the test loop. Python 3, standard library only, so there
is no `requirements.txt`.

## How to run

```
python3 regular_expression_automata_paper.py
```

The program asks for the regular expression, for example:

```
Enter Regular Expression: (a*b+a*ba+a*)*b
```

Operators: `+` for union, implicit concatenation, `*` for Kleene star,
parentheses, `ε` for the empty word and `∅` for the empty language.

## From the paper to the code

| Paper | Code |
| --- | --- |
| Section 2, regular expressions | `parse_regex()` |
| Section 3.1, Thompson automata, and Section 4.1, the prefix and suffix labelling schemes | `build_labeled()`, `make()` |
| Section 4.2, PreEA and SufEA | `quotient()`, which merges the states with the same label |
| Theorem 1, size bounds for the PreEA and the SufEA, and the language they accept | `quotient()`, checked by `equivalent()` |
| Theorem 2, the SufEA is isomorphic to the equation automaton | `quotient()` with the suffix label |
| Section 5, UniEA | `unified()` |
| Theorem 3, the UniEA construction and its properties | `unified()`, checked by `equivalent()` |
| Section 6, the further reduction, and Theorem 4, that it keeps the language | `further_reduce()` |
| The language check itself | `equivalent()` |

## Results

Every number below comes from my own run of the program.

States:

| Regular expression | Thompson | PreEA | SufEA | UniEA | UniEA after Section 6 |
| --- | --- | --- | --- | --- | --- |
| `(a+b)*ab` | 12 | 4 | 3 | 3 | 3 |
| `(a+b)*abb` | 14 | 5 | 4 | 4 | 4 |
| `(a*b+a*ba+a*)*b` | 24 | 5 | 6 | 4 | 2 |

Transitions:

| Regular expression | Thompson | PreEA | SufEA | UniEA | UniEA after Section 6 |
| --- | --- | --- | --- | --- | --- |
| `(a+b)*ab` | 14 | 7 | 4 | 4 | 4 |
| `(a+b)*abb` | 16 | 8 | 5 | 5 | 5 |
| `(a*b+a*ba+a*)*b` | 33 | 13 | 17 | 10 | 3 |

The paper's own example is the third row. The program gives PreEA 5 states,
SufEA 6, UniEA 4 and 2 after the Section 6 merge, which are the same numbers
the paper prints. The Thompson automaton built here has 24 states and 33
transitions, where the paper's figure has 26 states and 35 transitions. The
difference is the union: the paper's figure writes a union of several symbols
as nested two-input unions, while this program builds one n-ary union node for
the whole union. Building the same expression with nested two-input unions
gives exactly the paper's 26 states and 35 transitions, so the difference in
the counts comes from that choice, and both automata accept the same
language. Every construction
after the Thompson automaton gives exactly the paper's figures.

## Notes

* The PreEA and the SufEA are not ordered: either can be the smaller one. In
  the first two rows the SufEA is smaller, in the third row the PreEA is, which
  is why the unified automaton starts from the smaller of the two.
* In every run all four constructions came out equivalent to the Thompson
  automaton, PASS for each.
