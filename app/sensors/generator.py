"""Deterministic synthetic environmental sensor readings."""
def sample(node, rng):
    stamp = node.clock.tick()
    temperature = round(rng.uniform(19, 34), 2)
    humidity = round(rng.uniform(35, 80), 2)
    battery = round(max(0, 100 - (node.counter._positive.get(node.node_id, 0) + 1) * .2), 2)
    reading = (node.node_id, stamp, temperature, humidity, battery)
    node.readings.add(reading)
    node.counter.increment()
    for name, value in zip(("temperature", "humidity", "battery"), reading[2:]):
        node.set_latest(f"{node.node_id}:{name}", value)
    return reading
