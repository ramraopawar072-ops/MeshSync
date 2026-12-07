def summarize(sim):
    m = sim.metrics
    completed = m["delivered"] + m["dropped"]
    return {
        "ticks": sim.tick,
        "nodes_online": len(sim.online),
        "samples_generated": m["samples"],
        "coverage_percent": round(sim.agreement()*100, 2),
        "all_replicas_converged": sim.converged(),
        "messages_sent": m["sent"],
        "messages_delivered": m["delivered"],
        "messages_dropped": m["dropped"],
        "messages_in_flight": len(sim.queue),
        "delivery_percent_completed": round(100*m["delivered"]/completed, 2) if completed else None,
        "average_delivery_ticks": round(m["latency_sum"]/m["delivered"], 2) if m["delivered"] else None,
        "multihop_deliveries": m["multihop_delivered"],
        "data_hop_attempts": m["data_hops"],
        "data_bytes_attempted": m["data_bytes"],
        "route_discoveries": m["route_discoveries"],
        "control_transmissions": m["control_packets"],
        "duplicate_route_requests": m["duplicate_requests"],
        "route_failures": m["route_failures"],
        "route_cache_hits": m["cache_hits"],
    }
