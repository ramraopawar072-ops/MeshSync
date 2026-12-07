class LamportClock:
    def __init__(self):
        self.time = 0

    def tick(self) -> int:
        self.time += 1
        return self.time

    def receive(self, remote_time: int) -> int:
        self.time = max(self.time, remote_time)
        return self.tick()
