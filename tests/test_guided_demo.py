from app.dashboard.server import Lab

def test_complete_guided_demo(tmp_path):
    lab=Lab(tmp_path)
    s=lab.action({"action":"guided_start"})
    assert s["guided"]["stage"]==1
    original=s["routing"]["path"]
    for stage in (2,3,4):
        s=lab.action({"action":"guided_next"})
        assert s["guided"]["stage"]==stage
    assert s["routing"]["path"]!=original
    for _ in range(10):
        if s["guided"]["stage"]==5:
            break
        s=lab.action({"action":"guided_next"})
    assert s["guided"]["stage"]==5
    assert s["routing"]["trace"][-1]["status"]=="delivered"
    s=lab.action({"action":"guided_next"})
    assert s["guided"]["stage"]==6 and s["components"]==2
    assert s["metrics"]["coverage_percent"]<100
    total=s["total"]
    s=lab.action({"action":"guided_next"})
    assert s["guided"]["stage"]==7
    assert s["metrics"]["all_replicas_converged"]
    assert s["total"]==total
    assert lab.action({"action":"guided_exit"})["guided"] is None
