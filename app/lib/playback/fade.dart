/// Linear fade: 1 when [remaining] equals [window], 0 when [remaining] is 0.
///
/// The sleep timer uses this for its last ten seconds. Crossfade uses the
/// same curve: the outgoing song follows [fadeFraction], the incoming song
/// follows `1 - fadeFraction`.
double fadeFraction(Duration remaining, Duration window) {
  final total = window.inMilliseconds;
  if (total <= 0) return 0;
  return (remaining.inMilliseconds / total).clamp(0.0, 1.0);
}
