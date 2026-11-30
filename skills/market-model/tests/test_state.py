import state


def test_empty_state_shape():
    s = state.empty()
    assert set(s) == {"order", "has", "years", "monthly", "inputs", "evm_inputs", "fe_point"}
    assert s["years"] == [] and s["has"] == {"Market": False, "Market DCF": False, "Earnings vs Multiple": False}


def test_round_trip(tmp_path):
    import shutil
    import book
    import layout_decomp as LD
    import layout_market as LM
    from tabkit import W
    from test_layout_decomp import rows
    from test_layout_market import MONTHLY, FE_POINT
    P = str(tmp_path / "_market.xlsx")
    book.create(P)
    st = book.styles(P)
    wd, wm = W(st), W(st)
    dec = LD.lay(wd, rows(), LD.resolve_inputs({"threshold": 0.04}))
    mk = LM.lay(wm, MONTHLY, dec, LM.resolve_inputs({"pe_fear": 13.0}), FE_POINT)
    out = str(tmp_path / "o.xlsx")
    book.write(P, out, {"Earnings vs Multiple": (wd, dec["charts"]), "Market": (wm, mk["charts"])})
    shutil.copy(out, P)
    s = state.read(P)
    assert len(s["years"]) == len(rows()) and s["years"][3]["notes"]["ntm"] == "n"
    assert s["monthly"][0]["ntm"] == 310.0 and s["inputs"]["pe_fear"] == 13.0 and s["evm_inputs"]["threshold"] == 0.04
    assert s["fe_point"]["ntm"] == 414.0
    assert s["evm_inputs"]["periods"][1] == ("2011-latest", 2011, "latest")
