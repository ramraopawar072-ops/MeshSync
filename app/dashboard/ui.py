"""MeshSync network lab: approachable visual controls over the simulation engine."""
import json
from pathlib import Path
from tempfile import mkdtemp

import networkx as nx
import plotly.graph_objects as go
import streamlit as st

from app.metrics.summary import summarize
from app.simulation.engine import Simulation, demo


def total_readings(sim):
    return len(set().union(*(node.readings.values for node in sim.nodes.values())))


def groups(sim):
    return list(nx.connected_components(sim.graph()))


def topology(sim):
    position = nx.circular_layout(sim.base)
    graph = sim.graph()
    components = groups(sim)
    colors = ["#118879", "#477bd2", "#9462bf", "#b87b24"]
    fig = go.Figure()
    for active, color, dash, label in [
        (True, "#8298a5", "solid", "Connected link"),
        (False, "#d65b68", "dot", "Broken link"),
    ]:
        x, y = [], []
        for a, b in sim.base.edges:
            if graph.has_edge(a, b) == active:
                x.extend([position[a][0], position[b][0], None])
                y.extend([position[a][1], position[b][1], None])
        if x:
            fig.add_trace(go.Scatter(x=x,y=y,mode="lines",name=label,
                                     line=dict(color=color,width=3,dash=dash),hoverinfo="skip"))
    total = total_readings(sim)
    for index, group in enumerate(components + [set(sim.nodes)-sim.online]):
        ids = sorted(group)
        if not ids:
            continue
        offline = index == len(components)
        color = "#d65b68" if offline else colors[index % len(colors)]
        label = "Offline" if offline else (
            f"Group {index+1}" if len(components)>1 else "Online")
        fig.add_trace(go.Scatter(
            x=[position[i][0] for i in ids], y=[position[i][1] for i in ids],
            mode="markers+text", text=[f"N{i:02d}" for i in ids],
            textposition="top center", name=label,
            marker=dict(size=29,color=color,line=dict(color="#ffffff",width=1.5)),
            customdata=[[len(sim.nodes[i].readings.values),total] for i in ids],
            hovertemplate="%{text}<br>Readings stored: %{customdata[0]} of %{customdata[1]}<extra></extra>"))
    fig.update_layout(height=410,margin=dict(l=12,r=12,t=28,b=20),
                      xaxis=dict(visible=False,range=[-1.35,1.35]),
                      yaxis=dict(visible=False,range=[-1.25,1.35],scaleanchor="x"),
                      legend=dict(orientation="h",y=-.08),
                      plot_bgcolor="rgba(0,0,0,0)",paper_bgcolor="rgba(0,0,0,0)")
    return fig


def coverage_chart(sim):
    fig = go.Figure(go.Scatter(
        x=[r["tick"] for r in sim.history],y=[r["coverage"] for r in sim.history],
        mode="lines+markers",line=dict(color="#118879",width=3),
        hovertemplate="Step %{x}<br>%{y:.1f}% of readings known<extra></extra>"))
    fig.add_hline(y=100,line_dash="dot",line_color="#8298a5")
    for label, text in [("Network partitioned","Split"),("Network reconnected","Reconnected")]:
        ticks = [t for t,msg in sim.events if msg == label]
        if ticks:
            fig.add_vline(x=ticks[-1],line_dash="dash",line_color="#b87b24",
                          annotation_text=text,annotation_position="bottom right")
    fig.update_layout(height=290,margin=dict(l=12,r=12,t=20,b=12),
                      xaxis_title="Simulation step",yaxis=dict(range=[0,108],ticksuffix="%"),
                      paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)")
    return fig


def directory():
    root = Path("data/runs")
    root.mkdir(parents=True,exist_ok=True)
    return mkdtemp(prefix="mesh-",dir=root)


def reset():
    st.session_state.sim = Simulation(st.session_state.count,st.session_state.seed,
                                      st.session_state.loss/100,st.session_state.latency,directory())
    st.session_state.result = None
    st.session_state.notice = "New experiment ready."
    st.session_state.selected_node = 0


def run_demo():
    sim,before,duration = demo(st.session_state.count,st.session_state.seed,
                               st.session_state.loss/100,st.session_state.latency,directory())
    st.session_state.sim = sim
    st.session_state.result = (before,duration)
    st.session_state.notice = None
    st.session_state.selected_node = 0


def advance(count):
    sim = st.session_state.sim
    for _ in range(count):
        sim.step()
    st.session_state.result = None
    st.session_state.notice = f"Advanced {count} step(s). Online nodes collected and exchanged readings."


def toggle_partition():
    sim = st.session_state.sim
    sim.partition(not sim.partitioned)
    st.session_state.result = None
    st.session_state.notice = ("Network split into isolated groups. Add readings to see them diverge."
                               if sim.partitioned else "Links restored. Press Synchronize to share missing readings.")


def toggle_node():
    sim = st.session_state.sim
    node = st.session_state.selected_node
    if node in sim.online:
        sim.fail(node)
        message = f"N{node:02d} is offline. Its stored readings are safe."
    else:
        sim.recover(node)
        message = f"N{node:02d} is back online and restored its local readings."
    st.session_state.result = None
    st.session_state.notice = message


def synchronize():
    sim = st.session_state.sim
    ticks = sim.settle(100)
    st.session_state.result = None
    st.session_state.notice = (f"All replicas synchronized in {ticks} steps." if ticks is not None
                               else "Not fully synchronized after 100 steps. Check connections and offline nodes.")


def status(sim):
    if not sim.online:
        return "All nodes offline","Recover a node before collecting or sharing readings."
    if len(groups(sim)) > 1:
        return "Network disconnected","Isolated groups cannot share new readings with each other."
    if len(sim.online) < len(sim.nodes):
        return "Node offline","Remaining nodes can exchange readings. Recover the missing nodes to reach full agreement."
    if sim.converged():
        return "Fully synchronized","Every node has the same CRDT state."
    if total_readings(sim) == 0:
        return "Ready to collect","Add readings or run the guided demo to see the network in action."
    return "Synchronizing","Nodes have different copies of data. Synchronize to share the remaining updates."


def main():
    st.set_page_config(page_title="MeshSync | Network Lab",page_icon="◉",layout="wide",
                       initial_sidebar_state="collapsed")
    st.markdown("""<style>
    .block-container {max-width: 1250px; padding-top: 2.4rem; padding-bottom: 3rem;}
    h1 {letter-spacing: -.055em; font-weight: 750;}
    h2, h3 {letter-spacing: -.025em;}
    [data-testid="stMetricValue"] {font-size: 2rem; letter-spacing: -.045em;}
    [data-testid="stMetricLabel"] {opacity: .78;}
    [data-testid="stVerticalBlockBorderWrapper"] {border-radius: 9px;}
    [data-testid="stSidebar"] {border-right: 1px solid rgba(128,128,128,.18);}
    </style>""",unsafe_allow_html=True)
    for k,v in dict(count=10,seed=42,loss=5,latency=1).items():
        if k not in st.session_state:
            st.session_state[k] = v
    if "sim" not in st.session_state:
        reset()
    # Existing sessions from the previous UI remain usable.
    if "notice" not in st.session_state:
        st.session_state.notice = None
    if "selected_node" not in st.session_state:
        st.session_state.selected_node = 0
    with st.sidebar:
        st.header("Experiment settings")
        st.caption("Changes apply when starting a new experiment or guided demo.")
        st.slider("Number of nodes",3,20,key="count")
        st.slider("Packet loss per hop (%)",0,50,key="loss")
        st.slider("Time per network hop",1,5,key="latency")
        st.number_input("Random seed",min_value=0,step=1,key="seed")
        st.button("New experiment",on_click=reset,use_container_width=True)
        st.caption("All readings are synthetic. No actual devices or internet required.")

    sim = st.session_state.sim
    m = summarize(sim)
    total = total_readings(sim)
    title,detail = status(sim)
    st.caption("DISTRIBUTED SYSTEMS / INTERACTIVE LAB")
    left,right = st.columns([3,1],vertical_alignment="center")
    with left:
        st.title("MeshSync")
        st.markdown("**How a network shares data — even when connections fail.**")
    with right:
        st.button("Run guided demo",type="primary",on_click=run_demo,use_container_width=True)
        st.caption("Automatically split, recover and synchronize.")
    st.caption(f"Step {sim.tick}  ·  {len(sim.nodes)} nodes  ·  {sim.loss:.0%} packet loss per hop  ·  {sim.latency} step(s) per hop")
    if sim.converged():
        st.success(f"**{title}** — {detail}")
    elif len(groups(sim))>1 or len(sim.online)<len(sim.nodes):
        st.warning(f"**{title}** — {detail}")
    else:
        st.info(f"**{title}** — {detail}")

    if st.session_state.result is not None:
        before,duration = st.session_state.result
        with st.container(border=True):
            st.subheader("Guided demo · what happened")
            a,b,c = st.columns(3)
            a.markdown("**01 / Collect**\n\nNodes create and exchange readings for four steps.")
            b.markdown(f"**02 / Disconnect**\n\nTwo groups are isolated and a node fails. Coverage falls to **{before:.1%}**.")
            c.markdown(f"**03 / Recover**\n\n"+(f"Links and node restored. Full agreement in **{duration} steps**."
                        if duration is not None else "Links restored, but agreement was not reached within the limit."))
    if st.session_state.notice and sim.tick != 0:
        st.caption(st.session_state.notice)
    a,b,c,d = st.columns(4)
    a.metric("Nodes online",f"{len(sim.online)} / {len(sim.nodes)}",help="Nodes currently able to communicate.")
    b.metric("Unique readings",total,help="Distinct sensor samples stored anywhere in the network.")
    c.metric("Data shared",f"{sim.agreement():.0%}" if total else "—",help="Average fraction of all known readings stored by online nodes.")
    d.metric("Messages received",m["messages_delivered"],help="Successfully delivered state messages.")

    overview,details_tab,technical = st.tabs(["Network overview","Sensor data","Technical details"])
    with overview:
        left,right = st.columns([1.35,1],gap="large")
        with left:
            st.subheader("Network map")
            st.caption("Each circle is a sensor node. Solid lines show working connections; red dotted lines show broken ones. Different colors identify disconnected groups.")
            st.plotly_chart(topology(sim),use_container_width=True,config={"displayModeBar":False})
            if total:
                st.caption("Hover a node to compare the readings it knows with the total readings in the network.")
        with right:
            with st.container(border=True):
                st.subheader("Experiment controls")
                st.caption("1 / Generate sensor readings and exchange data.")
                x,y = st.columns(2)
                x.button("Add 1 step",on_click=advance,args=(1,),use_container_width=True)
                y.button("Add 5 steps",on_click=advance,args=(5,),use_container_width=True)
                st.divider()
                st.caption("2 / Introduce a network or node failure.")
                st.button("Reconnect network" if sim.partitioned else "Split network",
                          on_click=toggle_partition,use_container_width=True)
                x,y = st.columns([1,1.4],vertical_alignment="bottom")
                x.selectbox("Choose node",list(sim.nodes),format_func=lambda i:f"N{i:02d}",key="selected_node")
                selected = st.session_state.selected_node
                y.button("Take node offline" if selected in sim.online else "Recover node",
                         on_click=toggle_node,use_container_width=True)
                st.divider()
                st.caption("3 / Restore connections, then share missing data without generating new readings.")
                st.button("Synchronize",on_click=synchronize,use_container_width=True,
                          disabled=len(sim.online)!=len(sim.nodes) or len(groups(sim))>1)
                st.button("Reset experiment",on_click=reset,use_container_width=True)
        st.subheader("How much data has been shared?")
        st.caption("100% means online nodes know every reading. Full synchronization also requires matching CRDT metadata and all nodes online.")
        st.plotly_chart(coverage_chart(sim),use_container_width=True,config={"displayModeBar":False})
        if not total:
            st.caption("No readings yet. The initial coverage is defined as 100% when the data set is empty.")
    with details_tab:
        st.subheader("What each node knows")
        st.caption("Latest readings from each node, plus how many readings from the entire network it has stored.")
        rows = []
        for i,node in sim.nodes.items():
            vals = node.latest.values
            known = len(node.readings.values)
            rows.append({"Node":f"N{i:02d}","Status":"Online" if i in sim.online else "Offline",
                         "Readings stored":known,"Data known (%)":100*known/total if total else None,
                         "Temperature (°C)":vals.get(f"{i}:temperature"),
                         "Humidity (%)":vals.get(f"{i}:humidity"),"Battery (%)":vals.get(f"{i}:battery")})
        st.dataframe(rows,hide_index=True,use_container_width=True,column_config={
            "Data known (%)":st.column_config.ProgressColumn(min_value=0,max_value=100,format="%.0f%%")})
        node_id = st.selectbox("Inspect data stored on node",list(sim.nodes),format_func=lambda i:f"N{i:02d}")
        node = sim.nodes[node_id]
        st.markdown(f"**N{node_id:02d} knows {len(node.readings.values)} of {total} readings.**")
        with st.expander("View raw sensor samples"):
            st.dataframe([{"Origin":f"N{r[0]:02d}","Sample ID":r[1],"Temperature":r[2],
                           "Humidity":r[3],"Battery":r[4]} for r in sorted(node.readings.values)],
                         hide_index=True,use_container_width=True)
    with technical:
        st.subheader("Routing & synchronization")
        a,b,c = st.columns(3)
        a.metric("Multi-hop deliveries",m["multihop_deliveries"])
        b.metric("Route discoveries",m["route_discoveries"])
        c.metric("Messages dropped",m["messages_dropped"])
        st.caption("Route discovery finds a path through neighboring nodes; CRDT merging reconciles replicas without a central database.")
        with st.expander("CRDT replica internals"):
            st.dataframe([{"Node":f"N{i:02d}","PN counter":n.counter.value,"Lamport clock":n.clock.time,
                           "Members known":len(n.membership.members)} for i,n in sim.nodes.items()],
                         hide_index=True,use_container_width=True)
        with st.expander("Latest scheduled routes"):
            paths = [" → ".join(f"N{i:02d}" for i in p) for p in sim.last_paths]
            st.write(paths if paths else "No routes scheduled yet.")
            st.caption("Scheduled paths are not proof of successful delivery.")
        with st.expander("All simulation metrics"):
            st.dataframe([{"Metric":k.replace("_"," ").title(),"Value":str(v)} for k,v in m.items()],
                         hide_index=True,use_container_width=True)
        with st.expander("Network event log"):
            st.dataframe([{"Step":t,"Event":msg} for t,msg in reversed(sim.events)],
                         hide_index=True,use_container_width=True)
        st.download_button("Export metrics (JSON)",json.dumps(m,indent=2),
                           file_name="meshsync-metrics.json",mime="application/json")
        st.caption(f"Node-local SQLite files: {sim.store.directory}")
    st.divider()
    st.caption("MeshSync / Local simulation · CRDT data merging · AODV-inspired routing")


if __name__ == "__main__":
    main()
