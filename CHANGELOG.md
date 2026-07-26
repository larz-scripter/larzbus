# Changelog

## 0.1.0

First release. Pure Python, zero dependencies, thread-safe.

- EventBus: subscribe/on (decorator or direct), once, unsubscribe, on_error.
- publish/emit delivers Event(topic, data); returns handler results (sync) or
  runs handlers on a background thread (async_=True).
- Wildcard topics: "*" matches one segment, "**" matches all remaining.
- Dead-letter: a handler that raises doesn't break the publish; event+error go to
  on_error handlers and bus.dead_letters.
- subscribers()/clear() introspection.
- 17 tests.
