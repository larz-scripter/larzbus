"""larzbus test suite — pure stdlib unittest, zero dependencies."""

import threading
import unittest

from larzbus import EventBus


class TestBasic(unittest.TestCase):
    def test_publish_deliver(self):
        bus = EventBus()
        got = []
        bus.on("greet", lambda e: got.append(e.data))
        bus.publish("greet", "hi")
        self.assertEqual(got, ["hi"])

    def test_event_carries_topic_and_data(self):
        bus = EventBus()
        seen = []
        bus.on("user.created", lambda e: seen.append((e.topic, e.data)))
        bus.publish("user.created", {"id": 1})
        self.assertEqual(seen, [("user.created", {"id": 1})])

    def test_multiple_handlers(self):
        bus = EventBus()
        calls = []
        bus.on("t", lambda e: calls.append("a"))
        bus.on("t", lambda e: calls.append("b"))
        bus.publish("t")
        self.assertEqual(sorted(calls), ["a", "b"])

    def test_decorator(self):
        bus = EventBus()
        hits = []

        @bus.on("x")
        def handler(e):
            hits.append(1)

        bus.publish("x")
        self.assertEqual(len(hits), 1)

    def test_results_returned(self):
        bus = EventBus()
        bus.on("sum", lambda e: e.data + 1)
        bus.on("sum", lambda e: e.data + 2)
        self.assertEqual(sorted(bus.publish("sum", 10)), [11, 12])

    def test_no_subscribers(self):
        self.assertEqual(EventBus().publish("nobody"), [])


class TestWildcards(unittest.TestCase):
    def test_single_star(self):
        bus = EventBus()
        got = []
        bus.on("user.*", lambda e: got.append(e.topic))
        bus.publish("user.created")
        bus.publish("user.deleted")
        bus.publish("order.created")           # should NOT match
        self.assertEqual(got, ["user.created", "user.deleted"])

    def test_star_single_segment_only(self):
        bus = EventBus()
        got = []
        bus.on("a.*", lambda e: got.append(e.topic))
        bus.publish("a.b")
        bus.publish("a.b.c")                    # two segments -> no match
        self.assertEqual(got, ["a.b"])

    def test_double_star(self):
        bus = EventBus()
        got = []
        bus.on("a.**", lambda e: got.append(e.topic))
        bus.publish("a.b")
        bus.publish("a.b.c")
        bus.publish("a.b.c.d")
        self.assertEqual(got, ["a.b", "a.b.c", "a.b.c.d"])

    def test_exact_still_works(self):
        bus = EventBus()
        got = []
        bus.on("a.b.c", lambda e: got.append(1))
        bus.publish("a.b.c")
        bus.publish("a.b.x")
        self.assertEqual(len(got), 1)


class TestOnceUnsub(unittest.TestCase):
    def test_once(self):
        bus = EventBus()
        got = []
        bus.once("t", lambda e: got.append(1))
        bus.publish("t")
        bus.publish("t")
        self.assertEqual(len(got), 1)          # only first delivery

    def test_unsubscribe(self):
        bus = EventBus()
        got = []
        sub = bus.subscribe("t", lambda e: got.append(1))
        bus.publish("t")
        sub.unsubscribe()
        bus.publish("t")
        self.assertEqual(len(got), 1)


class TestDeadLetter(unittest.TestCase):
    def test_handler_error_does_not_break_publish(self):
        bus = EventBus()
        got = []
        bus.on("t", lambda e: (_ for _ in ()).throw(RuntimeError("boom")))
        bus.on("t", lambda e: got.append("ok"))
        bus.publish("t")
        self.assertEqual(got, ["ok"])          # second handler still ran
        self.assertEqual(len(bus.dead_letters), 1)

    def test_error_handler_called(self):
        bus = EventBus()
        errors = []
        bus.on_error(lambda topic, event, exc: errors.append((topic, str(exc))))
        bus.on("t", lambda e: (_ for _ in ()).throw(ValueError("nope")))
        bus.publish("t")
        self.assertEqual(errors, [("t", "nope")])


class TestAsync(unittest.TestCase):
    def test_async_delivery(self):
        bus = EventBus()
        done = threading.Event()
        received = []

        def handler(e):
            received.append(e.data)
            done.set()

        bus.on("t", handler)
        result = bus.publish("t", "payload", async_=True)
        self.assertIsNone(result)              # non-blocking
        self.assertTrue(done.wait(2))          # handler ran on a thread
        self.assertEqual(received, ["payload"])


class TestIntrospection(unittest.TestCase):
    def test_subscribers(self):
        bus = EventBus()
        bus.on("a.b", lambda e: None)
        bus.on("a.*", lambda e: None)
        self.assertEqual(len(bus.subscribers("a.b")), 2)   # exact + wildcard
        self.assertEqual(len(bus.subscribers()), 2)

    def test_clear(self):
        bus = EventBus()
        bus.on("t", lambda e: None)
        bus.clear()
        self.assertEqual(len(bus.subscribers()), 0)


if __name__ == "__main__":
    unittest.main()
