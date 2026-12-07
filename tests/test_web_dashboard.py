from app.dashboard.server import Lab, handler
from http.server import ThreadingHTTPServer
from threading import Thread
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import json
import pytest


def test_web_dashboard(tmp_path):
    lab=Lab(tmp_path)
    server=ThreadingHTTPServer(("127.0.0.1",0),handler(lab))
    thread=Thread(target=server.serve_forever,daemon=True)
    thread.start()
    base=f"http://127.0.0.1:{server.server_port}"

    def get(path):
        with urlopen(base+path) as r:
            return r.read()

    def action(name, **kw):
        req=Request(base+"/api/action",data=json.dumps(dict(action=name,**kw)).encode(),
                    headers={"Content-Type":"application/json","X-MeshSync":"1"})
        with urlopen(req) as r:
            return json.load(r)
    try:
        assert b"Network overview" in get("/")
        assert b"function render" in get("/app.js")
        assert b".shell" in get("/style.css")
        assert json.loads(get("/health"))=={"status":"ok"}
        initial=json.loads(get("/api/state"))
        for invalid in (None, 2, [], ""):
            with pytest.raises(HTTPError) as error:
                action(invalid)
            assert error.value.code == 400
            assert json.load(error.value)["error"] == "Choose a simulation action."
        assert json.loads(get("/api/state")) == initial
        assert initial["config"]["topology"]=="web"
        assert initial["positions"] is not None
        assert len(initial["edges"])>13
        assert action("reset",config={"count":10,"seed":42,"loss":5,"latency":1,"topology":"mesh"})["total"]==0
        assert len(json.loads(get("/api/state"))["edges"])==13
        assert action("link",a=1,b=8)["components"]==1
        assert next(e for e in action("link",a=1,b=8)["edges"] if {e["a"],e["b"]}=={1,8})["active"]
        assert action("reset",config={"count":10,"seed":42,"loss":5,"latency":1,"topology":"ring"})["total"]==0
        assert action("advance",count=1)["total"]==10
        assert action("partition")["components"]==2
        assert action("node",node=0)["metrics"]["nodes_online"]==9
        with pytest.raises(HTTPError):
            action("sync")
        action("node",node=0)
        action("partition")
        assert action("sync")["metrics"]["all_replicas_converged"]
        result=action("demo")
        assert result["total"]==85
        assert result["metrics"]["all_replicas_converged"]
        assert result["result"]["ticks"]==6
        assert action("reset",config={"count":8,"seed":42,"loss":5,"latency":1})["total"]==0
        assert len(json.loads(get("/api/state"))["nodes"])==8
        with pytest.raises(HTTPError):
            action("reset",config={"count":999,"seed":42,"loss":5,"latency":1})
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_reading_window_uses_logical_time_across_writers(tmp_path):
    lab = Lab(tmp_path)
    readings = lab.sim.nodes[0].readings
    for stamp in range(1, 102):
        readings.add((1, stamp, 22, 50, 99))
    readings.add((0, 101, 21, 49, 98))

    rows = lab.state()["nodes"][0]["readings"]
    assert len(rows) == 100
    assert [(r[0], r[1]) for r in rows[-2:]] == [(0, 101), (1, 101)]
    assert rows[0][1] == 3
