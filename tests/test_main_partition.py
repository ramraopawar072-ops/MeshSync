from app.dashboard.server import Lab

def test_inline_partition_simulation(tmp_path):
    lab=Lab(tmp_path)
    lab.action({"action":"simple_enter"})
    def run(stage):
        return lab.action({"action":"partition_demo_"+stage})
    normal=run("normal")
    assert normal["comparison"]["left"]==normal["comparison"]["right"]==normal["total"]==6
    split=run("split")
    c=split["comparison"]
    assert split["components"]==2 and c["left_only"]>0 and c["right_only"]>0
    assert c["shared"]+c["left_only"]+c["right_only"]==split["total"]
    reconnected=run("reconnect")
    assert reconnected["components"]==1 and reconnected["comparison"]==c
    merged=run("merge")
    assert merged["metrics"]["all_replicas_converged"]
    assert merged["comparison"]["left_only"]==merged["comparison"]["right_only"]==0
    assert merged["comparison"]["shared"]==split["total"]==merged["total"]
    assert len(lab.action({"action":"simple_leave"})["nodes"])==10


def test_advanced_partition_and_return_to_simple(tmp_path):
    lab=Lab(tmp_path)
    def run(stage):
        return lab.action({"action":"partition_demo_"+stage})
    normal=run("normal")
    assert len(normal["nodes"])==10
    assert normal["comparison"]["shared"]==10
    split=run("split")
    assert split["components"]==2
    assert split["comparison"]["left_only"]>0
    assert split["comparison"]["right_only"]>0
    connected=run("reconnect")
    assert connected["comparison"]==split["comparison"]
    merged=run("merge")
    assert merged["metrics"]["all_replicas_converged"]
    assert merged["comparison"]["shared"]==merged["total"]==40
    assert len(lab.action({"action":"simple_enter"})["nodes"])==6
    restored=lab.action({"action":"simple_leave"})
    assert restored["partition_demo"]["stage"]=="merged"
    assert restored["total"]==40
    assert lab.action({"action":"advance","count":1})["partition_demo"] is None


def test_rejected_split_preserves_experiment(tmp_path):
    import pytest

    lab = Lab(tmp_path)
    for neighbour in lab.sim.base.neighbors(0):
        lab.action({"action": "link", "a": 0, "b": neighbour})
    lab.action({"action": "node", "node": 1})
    before = lab.state()
    with pytest.raises(ValueError, match="Restore disabled links"):
        lab.action({"action": "partition_demo_split"})
    assert lab.state() == before
