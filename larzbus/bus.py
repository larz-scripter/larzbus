"""An in-process publish/subscribe event bus.

Decouple parts of an application: publishers announce that something happened;
subscribers react — without knowing about each other. larzbus adds the three
things ad-hoc callback lists usually lack:

* **Wildcard topics** — subscribe to ``user.*`` or ``order.**`` and receive every
  matching event, with the concrete topic available on the event.
* **Async delivery** — publish with ``async_=True`` and handlers run in a
  background thread, so a slow subscriber never blocks the publisher.
* **A dead-letter path** — a handler that raises doesn't take down the publish;
  the event and its error go to your error handlers and a ``dead_letters`` log.

    from larzbus import EventBus

    bus = EventBus()

    @bus.on("user.*")
    def audit(event):
        print(event.topic, event.data)

    bus.publish("user.created", {"id": 42})     # -> audit sees "user.created"
"""

import threading


class Event(object):
    """What a subscriber receives: the concrete ``topic`` and the ``data``."""

    __slots__ = ("topic", "data")

    def __init__(self, topic, data):
        self.topic = topic
        self.data = data

    def __repr__(self):
        return "Event(%r, %r)" % (self.topic, self.data)


def _match(pattern_parts, topic_parts):
    i = j = 0
    while i < len(pattern_parts):
        if pattern_parts[i] == "**":
            return True                          # matches all remaining segments
        if j >= len(topic_parts):
            return False
        if pattern_parts[i] == "*" or pattern_parts[i] == topic_parts[j]:
            i += 1
            j += 1
        else:
            return False
    return j == len(topic_parts)


class Subscription(object):
    def __init__(self, bus, pattern, handler, once):
        self.bus = bus
        self.pattern = pattern
        self.parts = pattern.split(".")
        self.handler = handler
        self.once = once
        self.active = True

    def unsubscribe(self):
        self.bus._remove(self)


class EventBus(object):
    def __init__(self):
        self._subs = []
        self._error_handlers = []
        self.dead_letters = []
        self._lock = threading.RLock()

    # -- subscription ------------------------------------------------------

    def subscribe(self, topic, handler=None, once=False):
        """Subscribe ``handler`` to ``topic`` (which may contain ``*``/``**``
        wildcards). Usable directly or as a decorator; returns a
        :class:`Subscription` (or the handler, when used as a decorator)."""
        def register(fn):
            sub = Subscription(self, topic, fn, once)
            with self._lock:
                self._subs.append(sub)
            fn._larzbus_sub = sub
            return fn
        if handler is not None:
            register(handler)
            return handler._larzbus_sub
        return register

    on = subscribe

    def once(self, topic, handler=None):
        """Subscribe for a single delivery, then auto-unsubscribe."""
        return self.subscribe(topic, handler, once=True)

    def on_error(self, handler):
        """Register a dead-letter handler ``handler(topic, event, exception)``."""
        self._error_handlers.append(handler)
        return handler

    def _remove(self, sub):
        with self._lock:
            sub.active = False
            if sub in self._subs:
                self._subs.remove(sub)

    # -- publishing --------------------------------------------------------

    def publish(self, topic, data=None, async_=False):
        """Publish an event. Returns the list of handler results (sync), or
        ``None`` when delivered asynchronously in a background thread."""
        topic_parts = topic.split(".")
        with self._lock:
            matched = [s for s in self._subs if _match(s.parts, topic_parts)]
        event = Event(topic, data)
        if async_:
            t = threading.Thread(target=self._dispatch, args=(matched, event),
                                 daemon=True)
            t.start()
            return None
        return self._dispatch(matched, event)

    emit = publish

    def _dispatch(self, matched, event):
        results = []
        for sub in matched:
            if not sub.active:
                continue
            try:
                results.append(sub.handler(event))
            except Exception as exc:             # noqa: BLE001
                self._dead(event, exc)
            if sub.once:
                self._remove(sub)
        return results

    def _dead(self, event, exc):
        self.dead_letters.append((event.topic, event, exc))
        for handler in self._error_handlers:
            try:
                handler(event.topic, event, exc)
            except Exception:
                pass

    # -- introspection -----------------------------------------------------

    def subscribers(self, topic=None):
        with self._lock:
            if topic is None:
                return list(self._subs)
            parts = topic.split(".")
            return [s for s in self._subs if _match(s.parts, parts)]

    def clear(self):
        with self._lock:
            self._subs = []
            self.dead_letters = []
