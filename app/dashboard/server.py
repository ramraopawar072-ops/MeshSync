"""Local, dependency-free HTTP interface for the MeshSync simulation."""
import json
from heapq import nlargest
from operator import itemgetter
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import mkdtemp
import argparse

import networkx as nx

from app.metrics.summary import summarize
from app.simulation.engine import Simulation, demo

ASSETS = Path(__file__).parent / "web"
ROOT = Path(__file__).resolve().parents[2]


class Lab:
    def __init__(self, directory=None):
        self.root = Path(directory or ROOT / "data/runs")
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.config = dict(count=10, seed=42, loss=5, latency=1, topology="web")
        self.result = None
        self.presentation = None
        self.routing = None
        self.guided = None
        self.simple_saved = None
        self.partition_demo = None
        self.notice = "Ready. Add readings or run the guided experiment."
        self.sim = self.new_sim()

    def new_sim(self):
        c = self.config
        return Simulation(c["count"], c["seed"], c["loss"]/100, c["latency"],
                          mkdtemp(prefix="web-", dir=self.root), topology=c["topology"])

    def state(self):
        s = self.sim
        graph = s.graph()
        total = len(set().union(*(n.readings.values for n in s.nodes.values())))
        groups = {i: g for g, component in enumerate(nx.connected_components(graph))
                  for i in component}
        nodes = []
        for i,n in s.nodes.items():
            values = n.latest.values
            recent = nlargest(100, n.readings.values, key=itemgetter(1, 0))
            nodes.append(dict(id=i, online=i in s.online, group=groups.get(i),
                              known=len(n.readings.values), clock=n.clock.time,
                              counter=n.counter.value, members=len(n.membership.members),
                              temperature=values.get(f"{i}:temperature"),
                              humidity=values.get(f"{i}:humidity"),
                              battery=values.get(f"{i}:battery"),
                              readings=[list(r) for r in reversed(recent)]))
        half=len(s.nodes)//2
        left=set().union(*(s.nodes[i].readings.values for i in range(half)))
        right=set().union(*(s.nodes[i].readings.values for i in range(half,len(s.nodes))))
        def sample_ids(readings):
            return [f"{chr(65+r[0]) if self.simple_saved is not None else f'N{r[0]:02d}'}:{r[1]}" for r in sorted(readings)[:12]]
        comparison=dict(left=len(left),right=len(right),shared=len(left&right),
                        left_only=len(left-right),right_only=len(right-left),
                        left_samples=sample_ids(left-right),right_samples=sample_ids(right-left),
                        left_nodes=list(range(half)),right_nodes=list(range(half,len(s.nodes))))
        return dict(config=self.config, metrics=summarize(s), nodes=nodes,
                    comparison=comparison, partition_demo=self.partition_demo,
                    total=total, components=len(set(groups.values())),
                    split=s.partitioned, edges=[dict(a=a,b=b,active=graph.has_edge(a,b),disabled=tuple(sorted((a,b))) in s.failed_links)
                                                for a,b in s.base.edges],
                    history=s.history, events=s.events[-100:], result=self.result,
                    notice=self.notice, presentation=self.presentation, guided=self.guided, routing=dict(self.routing, trace=s.packet_trace) if self.routing else None, positions=s.base.graph.get("positions"), paths=s.last_paths[-12:],
                    in_flight=[dict(a=p.path[h],b=p.path[h+1]) for _,_,h,p in s.queue[:150]])

    def capture_stage(self):
        s = self.sim
        total = len(set().union(*(n.readings.values for n in s.nodes.values())))
        self.presentation["snapshots"].append({
            "stage":self.presentation["stage"], "coverage":round(s.agreement()*100,2),
            "total":total, "online":len(s.online), "converged":s.converged(),
            "tick":s.tick, "known":[len(n.readings.values) for n in s.nodes.values()]})

    def live_discover(self):
        s,r=self.sim,self.routing
        r["available_path"]=s.router.discover(r["source"],r["target"],s.graph(),s.tick,s.metrics) or []
        return r["available_path"]

    def live_send(self):
        s,r=self.sim,self.routing
        if not r["available_path"]:
            r.update(phase="blocked",path=[],packet=None,retry=True)
            s.packet_trace=[]
            self.notice="No available route. Restore a node."
            return
        if not s.nodes[r["source"]].readings.values:
            s.generate()
        packet=s.send(r["source"],r["target"],s.graph(),track=True)
        r.update(path=packet.path,packet=packet.id,phase="sending",retry=False)
        if s.packet_trace[-1]["status"]=="dropped":
            r["phase"]="dropped"
        self.notice="Message queued." if r["phase"]=="sending" else "Packet lost. Send again to retry."

    def live_refresh(self):
        s,r=self.sim,self.routing
        previous=r["available_path"]
        available=self.live_discover()
        r["previous_path"]=previous
        if r["phase"]=="sending":
            pending=next(((h,p) for _,_,h,p in s.queue if p.id==r["packet"]),None)
            if pending:
                h,p=pending
                remaining=p.path[h:]
                graph=s.graph()
                if all(graph.has_edge(a,b) for a,b in zip(remaining,remaining[1:])):
                    self.notice="The in-flight message can continue."
                    return
                for _ in range(len(s.nodes)*s.latency+1):
                    s.advance_packet()
                    if s.packet_trace[-1]["status"] in ("dropped","delivered"):
                        break
                if s.packet_trace[-1]["status"]=="dropped":
                    self.live_send()
                    return
        if r.get("retry"):
            self.live_send()
        else:
            r.update(path=available,phase="ready" if available else "blocked",packet=None)
            s.packet_trace=[]
            self.notice=("Route updated." if available!=previous else "Route unchanged.") if available else "No available route."

    def live_action(self,data):
        action=data["action"]
        s=self.sim
        if action=="interactive_start":
            if self.routing and self.routing.get("mode")=="interactive":
                return self.state()
            self.presentation=self.guided=self.partition_demo=self.result=None
            self.routing={"mode":"interactive","phase":"ready","source":0,
                          "target":8 if len(s.nodes)>8 else len(s.nodes)-1,
                          "path":[],"available_path":[],"previous_path":[],
                          "packet":None,"retry":False}
            s.packet_trace=[]
            s.tracked_packet=None
            self.live_refresh()
            return self.state()
        r=self.routing
        if not r or r.get("mode")!="interactive":
            raise ValueError("Open Node simulation first.")
        if action=="interactive_select":
            source,target=data.get("source"),data.get("target")
            if any(type(i) is not int or i not in s.nodes for i in (source,target)) or source==target:
                raise ValueError("Choose two different nodes.")
            if r["phase"]=="sending":
                raise ValueError("Wait for the current message to finish.")
            r.update(source=source,target=target,retry=False)
            self.live_refresh()
        elif action=="interactive_toggle":
            node=data.get("node")
            if type(node) is not int or node not in s.nodes:
                raise ValueError("Choose a valid node.")
            if node in s.online:
                s.fail(node)
            else:
                s.recover(node)
            self.live_refresh()
        elif action=="interactive_restore_all":
            offline=sorted(set(s.nodes)-s.online)
            for node in offline:
                s.recover(node)
            if offline:
                self.live_refresh()
        elif action=="interactive_send":
            if r["phase"]=="sending":
                raise ValueError("A message is already travelling.")
            self.live_discover()
            self.live_send()
        elif action=="interactive_next":
            if r["phase"]=="sending":
                s.advance_packet()
                last=s.packet_trace[-1]["status"]
                if last in ("delivered","dropped"):
                    r["phase"]=last
                    self.notice="Message delivered." if last=="delivered" else "Packet lost. Send again to retry."
        else:
            raise ValueError("Unknown simulation action.")
        return self.state()

    def action(self, data):
        action = data.get("action")
        if not isinstance(action, str) or not action:
            raise ValueError("Choose a simulation action.")
        if action.startswith("interactive_"):
            return self.live_action(data)
        if action == "simple_enter":
            if self.simple_saved is None:
                self.simple_saved = (self.config, self.sim, self.result, self.presentation, self.routing, self.guided, self.notice, self.partition_demo)
            count = 4 if data.get("count")==4 else 6
            self.config = dict(count=count,seed=42,loss=0,latency=1,topology="ring" if count==4 else "web")
            self.sim = self.new_sim()
            self.result = self.presentation = self.routing = self.guided = self.partition_demo = None
            self.notice = "Ready."
            return self.state()
        if action == "simple_leave":
            if self.simple_saved is not None:
                self.config,self.sim,self.result,self.presentation,self.routing,self.guided,self.notice,self.partition_demo = self.simple_saved
                self.simple_saved = None
            return self.state()
        if action.startswith("partition_demo_"):
            if action=="partition_demo_normal":
                self.sim=self.new_sim()
                self.routing=self.guided=self.presentation=self.result=None
                self.sim.step()
                baseline=self.sim.settle(100)
                self.partition_demo={"stage":"normal","baseline_converged":baseline is not None}
                self.notice=("All nodes have shared the initial readings." if baseline is not None
                             else "Initial synchronization reached its step limit.")
            elif action=="partition_demo_split":
                if self.sim.partitioned:
                    raise ValueError("Reconnect the groups first.")
                if self.routing and self.routing["phase"] not in ("delivered","recovered"):
                    raise ValueError("Finish routing or choose Normal to reset.")
                s=self.sim
                # Validate the topology that will exist after recovering offline nodes.
                recovered_graph = s.base.copy()
                recovered_graph.remove_edges_from(s.failed_links)
                if not nx.is_connected(recovered_graph):
                    raise ValueError("Restore disabled links or choose Normal first.")
                for i in s.nodes:
                    if i not in s.online:
                        s.recover(i)
                self.routing=self.guided=self.presentation=self.result=None
                if not any(n.readings.values for n in s.nodes.values()):
                    s.step()
                s.settle(100)
                s.partition()
                for _ in range(3):
                    s.step()
                self.partition_demo={"stage":"split","before":round(s.agreement()*100,2)}
                self.notice="Both groups collected new readings independently."
            elif action=="partition_demo_reconnect":
                if not self.partition_demo or self.partition_demo["stage"]!="split":
                    raise ValueError("Split the network first.")
                self.sim.partition(False)
                self.partition_demo["stage"]="reconnected"
                self.notice="Links restored, but no synchronization has taken place yet."
            elif action=="partition_demo_merge":
                if not self.partition_demo or self.partition_demo["stage"]!="reconnected":
                    raise ValueError("Reconnect the groups first.")
                ticks=self.sim.settle(100)
                self.partition_demo.update(stage="merged",ticks=ticks)
                self.notice="CRDT synchronization finished." if ticks is not None else "Synchronization limit reached."
            else:
                raise ValueError("Unknown partition demo action.")
            return self.state()
        if action == "guided_start":
            self.action({"action":"routing_start","small":self.config["count"] if self.simple_saved is not None else 0})
            self.guided = {"stage":1}
            return self.state()
        if action == "guided_exit":
            self.guided = None
            self.routing = None
            self.presentation = None
            return self.state()
        if action == "guided_next":
            if not self.guided:
                raise ValueError("Start the demonstration first.")
            g=self.guided
            stage=g["stage"]
            if stage <= 4:
                self.action({"action":"routing_next", **({"node":data["node"]} if "node" in data else {})})
                phase=self.routing["phase"]
                g["stage"]={"first":1,"ready_fail":2,"failed":3,
                            "reroute":4,"delivered":5,"blocked":3}[phase]
            elif stage == 5:
                s=self.sim
                s.recover(self.routing["relay"])
                self.routing=None
                g["baseline_ticks"]=s.settle(100)
                s.partition()
                for _ in range(3):
                    s.step()
                g["partition_coverage"]=round(s.agreement()*100,2)
                g["stage"]=6
                self.notice="Two groups collected independent data."
            elif stage == 6:
                s=self.sim
                s.partition(False)
                g["recovery_ticks"]=s.settle(100)
                g["stage"]=7
                self.notice="Synchronization finished."
            else:
                raise ValueError("Restart the demonstration.")
            return self.state()
        if action == "routing_start":
            self.guided = None
            self.partition_demo = None
            # Controlled teaching experiment: isolate relay failure from random loss.
            small=data.get("small")
            count=4 if small==4 else 6 if small==6 else 10
            self.config = dict(count=count,seed=42,loss=0,latency=1,topology="ring" if count==4 else "web")
            self.sim = self.new_sim()
            self.presentation = None
            self.result = None
            s = self.sim
            s.generate()
            target=2 if count==4 else 5 if count==6 else 8
            packet = s.send(0,target,s.graph(),track=True)
            self.routing = {"phase":"first","source":0,"target":target,
                            "relay":packet.path[1],"original":packet.path,
                            "path":packet.path,"packet":packet.id}
            self.notice = "One tracked message is queued."
            return self.state()
        if action == "routing_exit":
            self.routing = None
            self.notice = "Manual controls restored."
            return self.state()
        if action == "routing_next":
            if not self.routing or self.routing.get("mode")=="interactive":
                raise ValueError("Start the routing demonstration first.")
            s = self.sim
            r = self.routing
            phase = r["phase"]
            if phase == "first":
                s.advance_packet()
                r["phase"] = "ready_fail"
                self.notice = "First hop arrived at the relay."
            elif phase == "ready_fail":
                node=data.get("node",r["relay"])
                if type(node) is not int or node not in s.online:
                    raise ValueError("Choose an online node.")
                # Only pending hops are affected. A node outside the remaining
                # route (including a sender that has already forwarded) need
                # not disrupt this packet.
                last=s.packet_trace[-1]
                pending=r["original"][r["original"].index(last["a"]):]
                affected=node in pending
                if affected:
                    while node not in (last["a"],last["b"]):
                        s.advance_packet()
                        last=s.packet_trace[-1]
                r["relay"]=node
                s.fail(node)
                if affected:
                    s.advance_packet()
                r["phase"]="failed"
                r["original_dropped"]=affected
                r["failed_trace"]=list(s.packet_trace)
                self.notice="Original packet dropped." if affected else "Node offline; remaining route still works."
            elif phase in ("failed","blocked"):
                if phase=="failed" and not r.get("original_dropped",True):
                    r.update(phase="reroute",rerouted=False)
                    self.notice="The original route is still available."
                else:
                    if phase=="blocked":
                        s.recover(r["relay"])
                    packet=s.send(r["source"],r["target"],s.graph(),track=True)
                    if packet is None:
                        r.update(phase="blocked",path=[])
                        self.notice="No available route. Restore the offline node to retry."
                    else:
                        r.update(phase="reroute",path=packet.path,packet=packet.id,
                                 rerouted=packet.path!=r["original"])
                        self.notice="Route discovered from the current network; a new packet is queued."
            elif phase == "reroute":
                s.advance_packet()
                if any(e["status"]=="delivered" for e in s.packet_trace):
                    r["phase"] = "delivered"
                    self.notice = "Replacement packet delivered and merged."
                else:
                    self.notice = "Next hop received."
            elif phase == "delivered":
                s.recover(r["relay"])
                r["phase"] = "recovered"
                self.notice = "Failed relay recovered."
            else:
                raise ValueError("Restart the routing demonstration.")
            return self.state()
        if action == "presentation_start":
            self.partition_demo = None
            self.guided = None
            self.routing = None
            self.sim = self.new_sim()
            self.result = None
            for _ in range(4):
                self.sim.step()
            self.sim.settle(100)
            self.presentation = {"stage": 1, "snapshots": []}
            self.capture_stage()
            self.notice = "Normal operation demonstrated."
            return self.state()
        if action == "presentation_exit":
            self.presentation = None
            self.notice = "Manual controls restored."
            return self.state()
        if action == "presentation_next":
            if not self.presentation or self.presentation["stage"] >= 4:
                raise ValueError("Start a new guided presentation.")
            s = self.sim
            stage = self.presentation["stage"] + 1
            if stage == 2:
                s.partition()
                s.fail(len(s.nodes)-1)
                for _ in range(5):
                    s.step()
                self.notice = "Groups disconnected; one device is offline."
            elif stage == 3:
                s.partition(False)
                s.recover(len(s.nodes)-1)
                self.notice = "Connections restored; synchronization has not yet run."
            elif stage == 4:
                ticks = s.settle(100)
                self.presentation["recovery_ticks"] = ticks
                self.notice = "Synchronization finished." if ticks is not None else "Convergence limit reached."
            self.presentation["stage"] = stage
            self.capture_stage()
            return self.state()
        if action in ("reset", "demo"):
            if "config" in data:
                config = data["config"]
                limits = {"count":(3,20),"seed":(0,2**31-1),"loss":(0,50),"latency":(1,5)}
                if not isinstance(config,dict) or set(config) not in (set(limits),set(limits)|{"topology"}):
                    raise ValueError("Invalid experiment configuration.")
                for k,(lo,hi) in limits.items():
                    if type(config[k]) is not int or not lo <= config[k] <= hi:
                        raise ValueError("Invalid "+k)
                topology = config.get("topology", self.config["topology"])
                if topology not in ("ring","mesh","web"):
                    raise ValueError("Invalid topology")
                self.config = dict(config, topology=topology)
            self.presentation = None
            self.routing = None
            self.guided = None
            self.partition_demo = None
            if action=="reset":
                self.sim = self.new_sim()
                self.result = None
                self.notice = "New experiment ready."
            else:
                c=self.config
                self.sim,before,ticks=demo(c["count"],c["seed"],c["loss"]/100,c["latency"],
                                           mkdtemp(prefix="web-demo-",dir=self.root), topology=c["topology"])
                self.result=dict(before=before*100,ticks=ticks)
                self.notice="Guided experiment finished."
            return self.state()
        if self.presentation or self.routing:
            raise ValueError("Exit the demonstration to use manual controls.")
        s=self.sim
        if action=="advance":
            count=data.get("count",1)
            if type(count) is not int or count not in (1,5):
                raise ValueError("Choose one or five steps.")
            for _ in range(count):
                s.step()
            message=f"Advanced {count} step(s); sensors collected and exchanged readings."
        elif action=="partition":
            s.partition(not s.partitioned)
            message="Network split into isolated groups." if s.partitioned else "Connections restored. Synchronize to share missing readings."
        elif action=="link":
            a,b=data.get("a"),data.get("b")
            if type(a) is not int or type(b) is not int:
                raise ValueError("Invalid link")
            enabled=s.toggle_link(a,b)
            message=f"Link {a:02d}–{b:02d} {'restored' if enabled else 'disabled'}. Routes will be rediscovered as needed."
        elif action=="node":
            i=data.get("node")
            if type(i) is not int or i not in s.nodes:
                raise ValueError("Unknown node.")
            if i in s.online:
                s.fail(i)
                message=f"Node {i:02d} offline. Its stored data is safe."
            else:
                s.recover(i)
                message=f"Node {i:02d} restored from local storage."
        elif action=="sync":
            if len(s.online)!=len(s.nodes) or not nx.is_connected(s.graph()):
                raise ValueError("Restore connections and offline nodes first.")
            ticks=s.settle(100)
            message=f"All replicas synchronized in {ticks} steps." if ticks is not None else "Not synchronized within 100 steps."
        else:
            raise ValueError("Unknown action.")
        self.result=None
        self.partition_demo=None
        self.notice=message
        return self.state()


def handler(lab):
    class Handler(BaseHTTPRequestHandler):
        def send(self, data, content_type, status=200):
            self.send_response(status)
            self.send_header("Content-Type",content_type)
            self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy","default-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; object-src 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)

        def reply(self, obj, status=200):
            self.send(json.dumps(obj).encode(), "application/json; charset=utf-8", status)

        def local_host(self):
            return self.headers.get("Host") in (f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}")

        def do_GET(self):
            if not self.local_host():
                return self.reply({"error":"Local access only"},403)
            if self.path=="/api/state":
                with lab.lock:
                    return self.reply(lab.state())
            if self.path=="/health":
                return self.reply({"status":"ok"})
            assets={"/":("index.html","text/html"),"/style.css":("style.css","text/css"),"/app.js":("app.js","text/javascript")}
            if self.path not in assets:
                return self.reply({"error":"Not found"},404)
            name,content_type=assets[self.path]
            self.send((ASSETS/name).read_bytes(),content_type+"; charset=utf-8")

        def do_POST(self):
            if not self.local_host() or self.headers.get("Origin") not in (None,"http://"+self.headers.get("Host","")):
                return self.reply({"error":"Local access only"},403)
            if self.path!="/api/action":
                return self.reply({"error":"Not found"},404)
            if self.headers.get("X-MeshSync")!="1" or self.headers.get_content_type()!="application/json":
                return self.reply({"error":"Invalid request"},403)
            try:
                size=int(self.headers.get("Content-Length","0"))
                if not 0<size<=8192:
                    raise ValueError("Invalid request size.")
                data=json.loads(self.rfile.read(size))
                if not isinstance(data,dict):
                    raise ValueError("Invalid request.")
                with lab.lock:
                    return self.reply(lab.action(data))
            except (ValueError,TypeError,KeyError) as e:
                self.reply({"error":str(e)},400)

    return Handler


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=8502)
    args=parser.parse_args()
    server=ThreadingHTTPServer(("127.0.0.1",args.port),handler(Lab()))
    print(f"MeshSync dashboard: http://127.0.0.1:{args.port}",flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__=="__main__":
    main()
