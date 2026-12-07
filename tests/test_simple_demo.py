from app.dashboard.server import Lab

def test_four_device_demo_preserves_advanced(tmp_path):
    lab=Lab(tmp_path)
    lab.action({"action":"advance","count":1})
    original=lab.sim
    s=lab.action({"action":"simple_enter","count":4})
    assert len(s["nodes"])==4 and len(s["edges"])==4
    s=lab.action({"action":"guided_start"})
    assert s["routing"]["path"]==[0,1,2]
    s=lab.action({"action":"guided_next"})
    assert s["guided"]["stage"]==2
    s=lab.action({"action":"guided_next"})
    assert not s["nodes"][1]["online"]
    s=lab.action({"action":"guided_next"})
    assert s["routing"]["path"]==[0,3,2]
    for _ in range(2):
        s=lab.action({"action":"guided_next"})
    assert s["guided"]["stage"]==5
    s=lab.action({"action":"guided_next"})
    assert s["components"]==2
    assert s["metrics"]["coverage_percent"]<100
    s=lab.action({"action":"guided_next"})
    assert s["metrics"]["all_replicas_converged"]
    s=lab.action({"action":"simple_leave"})
    assert lab.sim is original and s["total"]==10
    assert len(s["nodes"])==10

def test_six_node_main_demo(tmp_path):
    lab=Lab(tmp_path)
    s=lab.action({"action":"simple_enter"})
    assert len(s["nodes"])==6 and len(s["edges"])==9
    s=lab.action({"action":"guided_start"})
    assert s["routing"]["path"]==[0,1,4,5]
    for stage in (2,3,4):
        s=lab.action({"action":"guided_next"})
        assert s["guided"]["stage"]==stage
    assert s["routing"]["path"]==[0,2,3,5]
    for _ in range(3):
        s=lab.action({"action":"guided_next"})
    assert s["guided"]["stage"]==5
    s=lab.action({"action":"guided_next"})
    assert s["components"]==2 and s["metrics"]["coverage_percent"]<100
    s=lab.action({"action":"guided_next"})
    assert s["metrics"]["all_replicas_converged"]
    assert len(lab.action({"action":"simple_leave"})["nodes"])==10


def test_choose_second_relay(tmp_path):
    import pytest
    lab=Lab(tmp_path)
    lab.action({"action":"simple_enter"})
    lab.action({"action":"guided_start"})
    lab.action({"action":"guided_next"})
    with pytest.raises(ValueError):
        lab.action({"action":"guided_next","node":-1})
    s=lab.action({"action":"guided_next","node":4})
    assert s["guided"]["stage"]==3
    assert s["routing"]["relay"]==4
    assert not s["nodes"][4]["online"] and s["nodes"][1]["online"]
    assert s["routing"]["trace"][-1]["status"]=="dropped"
    s=lab.action({"action":"guided_next"})
    assert 4 not in s["routing"]["path"]
    while s["guided"]["stage"]==4:
        s=lab.action({"action":"guided_next"})
    assert s["routing"]["trace"][-1]["status"]=="delivered"
    s=lab.action({"action":"partition_demo_split"})
    assert s["nodes"][4]["online"]
    lab.action({"action":"partition_demo_reconnect"})
    assert lab.action({"action":"partition_demo_merge"})["metrics"]["all_replicas_converged"]

def test_failure_off_original_path(tmp_path):
    lab=Lab(tmp_path)
    lab.action({"action":"simple_enter"})
    lab.action({"action":"guided_start"})
    lab.action({"action":"guided_next"})
    s=lab.action({"action":"guided_next","node":2})
    assert not s["nodes"][2]["online"]
    assert not s["routing"]["original_dropped"]
    s=lab.action({"action":"guided_next"})
    assert not s["routing"]["rerouted"]
    while s["guided"]["stage"]==4:
        s=lab.action({"action":"guided_next"})
    assert s["routing"]["trace"][-1]["status"]=="delivered"

def test_unreachable_receiver_and_recovery(tmp_path):
    lab=Lab(tmp_path)
    lab.action({"action":"simple_enter"})
    lab.action({"action":"guided_start"})
    lab.action({"action":"guided_next"})
    s=lab.action({"action":"guided_next","node":5})
    assert s["routing"]["original_dropped"]
    s=lab.action({"action":"guided_next"})
    assert s["routing"]["phase"]=="blocked" and s["routing"]["path"]==[]
    s=lab.action({"action":"guided_next"})
    assert s["nodes"][5]["online"]
    while s["guided"]["stage"]==4:
        s=lab.action({"action":"guided_next"})
    assert s["routing"]["phase"]=="delivered"
