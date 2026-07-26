"""larzbus — an in-process pub/sub event bus. Pure Python, zero dependencies.

Decouple your app: publishers announce events, subscribers react, neither knows
about the other. With three things ad-hoc callback lists lack — **wildcard
topics**, optional **async (threaded) delivery**, and a **dead-letter path** so a
throwing handler never breaks the publish.

    from larzbus import EventBus

    bus = EventBus()

    @bus.on("user.*")
    def audit(event):
        log(event.topic, event.data)

    bus.publish("user.created", {"id": 42})       # audit fires
    bus.publish("email.sent", payload, async_=True)   # handlers run off-thread

    @bus.on_error
    def failed(topic, event, exc):
        ...                                        # dead-letter for handler errors

Part of the Larz stack — https://github.com/larz-scripter/larzbus
"""

from .bus import Event, EventBus, Subscription

__version__ = "0.1.0"

__all__ = ["EventBus", "Event", "Subscription", "__version__"]
