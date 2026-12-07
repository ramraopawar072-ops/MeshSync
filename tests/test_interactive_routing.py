from app.dashboard.server import Lab

def test_interactive_route_changes(tmp_path):
    lab=Lab(tmp_path)
    original=lab.sim
    s=lab.action({"action":"interactive_start"})
    route=s["routing"]["available_path"]
    assert len(route)>2
    node=route[1]
    s=lab.action({"action":"interactive_toggle","node":node})
    assert not s["nodes"][node]["online"]
    assert node not in s["routing"]["available_path"]
    assert s["routing"]["available_path"]!=route
    assert lab.sim is original
    s=lab.action({"action":"interactive_toggle","node":8})
    assert s["routing"]["available_path"]==[]
    assert s["routing"]["phase"]=="blocked"
    s=lab.action({"action":"interactive_toggle","node":8})
    assert s["routing"]["available_path"]
    s=lab.action({"action":"interactive_toggle","node":node})
    assert s["routing"]["available_path"]==route
    s=lab.action({"action":"interactive_select","source":1,"target":6})
    assert s["routing"]["available_path"][0]==1
    assert s["routing"]["available_path"][-1]==6

def test_inflight_retries_on_failure(tmp_path):
    lab=Lab(tmp_path)
    lab.config["loss"]=0
    lab.sim=lab.new_sim()
    lab.action({"action":"interactive_start"})
    s=lab.action({"action":"interactive_send"})
    first=s["routing"]["packet"]
    node=s["routing"]["path"][1]
    s=lab.action({"action":"interactive_toggle","node":node})
    assert s["routing"]["packet"]!=first
    assert node not in s["routing"]["path"]
    assert s["metrics"]["messages_dropped"]>=1
    for _ in range(30):
        if s["routing"]["phase"]!="sending":
            break
        s=lab.action({"action":"interactive_next"})
    assert s["routing"]["phase"]=="delivered"


def test_restore_all_interactive_nodes(tmp_path):
    lab=Lab(tmp_path)
    initial=lab.action({"action":"interactive_start"})
    original=initial["routing"]["available_path"]
    sim=lab.sim
    for node in (0,1,8):
        lab.action({"action":"interactive_toggle","node":node})
    assert lab.state()["routing"]["available_path"]==[]
    before=lab.state()["total"]
    restored=lab.action({"action":"interactive_restore_all"})
    assert all(n["online"] for n in restored["nodes"])
    assert restored["routing"]["available_path"]==original
    assert restored["total"]==before
    assert lab.sim is sim
    again=lab.action({"action":"interactive_restore_all"})
    assert again["routing"]["available_path"]==original
