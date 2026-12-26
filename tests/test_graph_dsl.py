"""Test dell'interprete: programmi di esempio, semantica del linguaggio e REPL."""
import builtins

import matplotlib

matplotlib.use("Agg")  # PLOT senza finestre

import pytest

import graph_dsl as dsl


def run(code, capsys):
    """Esegue un programma e restituisce le righe stampate, senza il prefisso."""
    env, state = dsl.create_initial_env_state()
    dsl.execute_seq(dsl.parse(code), env, state)
    return [r.removeprefix("OUTPUT >> ") for r in capsys.readouterr().out.splitlines()]


def repl(lines, monkeypatch, capsys):
    """Esegue il REPL con le righe date; finite le righe, simula Ctrl-D."""
    it = iter(lines)

    def fake_input(prompt=""):
        try:
            return next(it)
        except StopIteration:
            raise EOFError

    monkeypatch.setattr(builtins, "input", fake_input)
    dsl.REPL()
    return capsys.readouterr().out


# --- programmi di esempio ---

def test_built_in_examples(capsys):
    dsl.run_tests()
    out = capsys.readouterr().out
    assert out.count("[✓] Test Superato") == 9
    assert "[X]" not in out
    assert "ERRORE" not in out


def test_readme_example(capsys):
    code = """
    var G1 = {A-B, B-C, C-A};
    var G2 = {C-D, D-E};
    var G  = UNIONE(G1, G2);
    PRINT DISTANZA(G, A, E);
    PLOT G
    """
    assert run(code, capsys) == ["3"]


# --- espressioni e memoria ---

@pytest.mark.parametrize("expr, expected", [
    ("2 + 3", "5"),
    ("7 / 2", "3"),
    ("3 >= 3", "True"),
    ("1 == 2", "False"),
    ("(1 < 2) AND (2 < 1)", "False"),
    ("(1 < 2) OR (2 < 1)", "True"),
])
def test_operators(expr, expected, capsys):
    assert run(f"PRINT {expr}", capsys) == [expected]


def test_while_updates_the_store(capsys):
    assert run("var n = 3; WHILE n > 0 DO PRINT n; n <- n - 1 DONE; PRINT n", capsys) == ["3", "2", "1", "0"]


def test_if_takes_the_right_branch(capsys):
    assert run("IF 1 > 2 THEN PRINT 1 ELSE PRINT 2 ENDIF", capsys) == ["2"]


def test_static_scoping(capsys):
    assert run("var x = 10; DEF f(y) = x + y; var x = 100; PRINT f(1)", capsys) == ["11"]


def test_assignment_to_undeclared_variable():
    env, state = dsl.create_initial_env_state()
    with pytest.raises(ValueError, match="non dichiarata"):
        dsl.execute_seq(dsl.parse("x <- 1"), env, state)


# --- operazioni sui grafi ---

def graph(nodes, edges):
    return dsl.Graph(set(nodes), set(edges))


def test_union_and_intersection():
    g1, g2 = graph("ABC", [("A", "B"), ("B", "C")]), graph("BCD", [("B", "C"), ("C", "D")])
    assert dsl.union(g1, g2) == graph("ABCD", [("A", "B"), ("B", "C"), ("C", "D")])
    assert dsl.intersect(g1, g2) == graph("BC", [("B", "C")])


def test_glue_merges_the_two_nodes():
    g = dsl.glue(graph("AB", [("A", "B")]), graph("XY", [("X", "Y")]), "B", "X")
    assert g == graph(["A_1", "B_X", "Y_2"], [("A_1", "B_X"), ("B_X", "Y_2")])


def test_distance():
    g = graph("ABCDE", [("A", "B"), ("B", "C"), ("C", "D"), ("A", "D")])
    assert dsl.short_path(g, "A", "A") == 0
    assert dsl.short_path(g, "A", "C") == 2
    assert dsl.short_path(g, "C", "A") == 2  # archi non orientati
    with pytest.raises(ValueError, match="Nessun percorso"):
        dsl.short_path(g, "A", "E")


# --- REPL ---

def test_repl_keeps_state_between_lines(monkeypatch, capsys):
    out = repl(["var x = 2", "x <- x + 3", "PRINT x", "exit"], monkeypatch, capsys)
    assert "OUTPUT >> 5" in out
    assert "ERRORE" not in out


def test_repl_survives_an_error(monkeypatch, capsys):
    out = repl(["PRINT (", "PRINT 7", "exit"], monkeypatch, capsys)
    assert "ERRORE" in out
    assert "OUTPUT >> 7" in out


def test_repl_exits_on_ctrl_d(monkeypatch, capsys):
    assert "OUTPUT >> 1" in repl(["PRINT 1"], monkeypatch, capsys)


def test_repl_exits_on_ctrl_c(monkeypatch, capsys):
    def interrupted(prompt=""):
        raise KeyboardInterrupt

    monkeypatch.setattr(builtins, "input", interrupted)
    dsl.REPL()
