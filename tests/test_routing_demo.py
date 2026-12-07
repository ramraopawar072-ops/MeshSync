from app.dashboard.server import Lab

def test_routing_walkthrough(tmp_path):
    lab=Lab(tmp_path)
    s=lab.action({"action":"routing_start"})
    r=s["routing"]
    original=r["path"]
    assert len(original)>=3
    assert r["trace"][-1]["status"]=="queued"
    s=lab.action({"action":"routing_next"})
    assert s["routing"]["phase"]=="ready_fail"
    assert len([e for e in s["routing"]["trace"] if e["status"]=="arrived"])==1
    s=lab.action({"action":"routing_next"})
    r=s["routing"]
    assert r["phase"]=="failed"
    assert r["trace"][-1]["status"]=="dropped"
    assert not s["nodes"][r["relay"]]["online"]
    s=lab.action({"action":"routing_next"})
    assert s["routing"]["path"]!=original
    assert s["routing"]["relay"] not in s["routing"]["path"]
    while s["routing"]["phase"]=="reroute":
        s=lab.action({"action":"routing_next"})
    assert s["routing"]["phase"]=="delivered"
    assert s["routing"]["trace"][-1]["status"]=="delivered"
    assert s["nodes"][8]["known"]==2
    s=lab.action({"action":"routing_next"})
    assert s["routing"]["phase"]=="recovered"
    assert s["metrics"]["nodes_online"]==10
