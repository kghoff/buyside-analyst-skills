import state


def test_empty_state_shape():
    s = state.empty()
    assert set(s) == {"order", "has", "years", "monthly", "inputs", "evm_inputs", "fe_point"}
    assert s["years"] == [] and s["has"] == {"Market": False, "Market DCF": False, "Earnings vs Multiple": False}
