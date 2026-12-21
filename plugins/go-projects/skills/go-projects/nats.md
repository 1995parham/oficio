# JetStream from Go (jsm.go and nats.go)

Read this when the code talks to NATS JetStream.

When working with JetStream from Go:

- Use `Consumer.LatestState()` returning `api.ConsumerInfo`. There is no `State()` or `Info()` method.
- `api.SequenceInfo.Last` is `*time.Time`, **nil for consumers that have never acked**. Always nil-check before dereferencing.
- `api.ConsumerInfo.Created` is `time.Time` (not a pointer). Use it when the ack floor is nil and you still want an "age."
- For consumer-not-found, check via `api.IsNatsError(err, 10014)` — there's no sentinel `ErrConsumerNotFound`.
- For mass operations the CLI rejects (e.g. consumer names starting with `-`), fall through to the JetStream API subject directly: `nats req '$JS.API.CONSUMER.DELETE.<stream>.<consumer>' ""`.
