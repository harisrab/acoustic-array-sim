from acoustic_array_sim.scenario import load_scenario


def test_example_scenario_loads() -> None:
    scenario = load_scenario("examples/basic_scenario.json")
    assert scenario.world.width_m == 1000.0
    assert len(scenario.nodes) == 3
    assert scenario.source.signal.kind == "drone_like"
