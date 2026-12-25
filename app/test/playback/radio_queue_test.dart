import 'package:flutter_test/flutter_test.dart';

import 'playback_engine_test.dart' show Harness;

void main() {
  test(
      'a radio\'s queue is like any other: Play next and Add to queue go ahead of the songs the radio brought',
      () async {
    final h = await Harness.start();
    addTearDown(h.dispose);
    await h.engine
        .playTracks([h.tracks[0]], sourceName: 'radio', sourceId: 'radio:t1');
    await h.engine.appendToSource(h.tracks[1]);
    await h.engine.addToQueue(h.tracks[2]);
    await h.engine.playNext(h.tracks[3]);
    await h.engine.appendToSource(h.tracks[4]);
    await h.settle();

    expect([for (final i in h.engine.queue.items) i.id],
        ['t1', 't4', 't3', 't2', 't5']);
    expect(h.engine.snapshot.sourceId, 'radio:t1',
        reason: 'the radio is still what plays: it goes on');
  });
}
