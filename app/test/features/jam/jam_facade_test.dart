import 'dart:async';

import 'package:audio_service/audio_service.dart';
import 'package:encore/data/jam/jam_models.dart';
import 'package:encore/data/jam/jam_server.dart';
import 'package:encore/features/jam/jam_facade.dart';
import 'package:encore/features/jam/jam_songs.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:encore/playback/encore_audio_handler.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/factories.dart';
import '../../support/fake_jam_server.dart';
import '../../support/test_app.dart';

class _Link implements JamLink {
  @override
  JamSnapshot? jam;
  @override
  bool inJam = false;
  @override
  bool iSound = true;
  @override
  bool loading = false;
  @override
  String playerIdOf(String songRef) => songRef;
  final StreamController<void> changed = StreamController.broadcast();
  final List<Map<String, Object?>> sent = [];
  final List<JamWanted> wanted = [];
  final List<String> said = [];
  List<String>? refs = ['sr_found'];
  bool takes = true;

  Future<void> close() => changed.close();

  @override
  Stream<void> get changes => changed.stream;
  @override
  int positionNowMs() => 42000;
  @override
  bool pausedHere = false;
  int resumed = 0;

  @override
  Future<void> resumeHere() async {
    resumed++;
    pausedHere = false;
  }

  @override
  Future<bool> send(JamCommand command) async {
    sent.add(command.json);
    return takes;
  }

  @override
  Future<List<String>?> refsFor(List<JamWanted> asked) async {
    wanted.addAll(asked);
    return refs;
  }

  @override
  void say(String message) => said.add(message);
}

void main() {
  late FakePlaybackFacade engine;
  late _Link link;
  late JamPlaybackFacade facade;

  setUp(() {
    engine = FakePlaybackFacade();
    link = _Link();
    facade = JamPlaybackFacade(engine: engine, link: link);
    addTearDown(facade.dispose);
    addTearDown(link.close);
  });

  void enter({int index = 1, bool playing = true}) {
    link
      ..inJam = true
      ..jam = snapshot(playing: playing, index: index);
  }

  final song = StreamedTrack(
      id: 'deezer:9', title: 'Nine', uri: Uri.parse('jam:9'), artist: 'Artist');

  test('outside a Jam it is the ordinary player', () async {
    await facade.play();
    await facade.pause();
    await facade.setSpeed(1.5);
    expect(engine.calls, ['play', 'pause', 'speed(1.5)']);
    expect(link.sent, isEmpty);
  });

  test('in a Jam every button is a press about the song that is on', () async {
    enter();
    await facade.play();
    await facade.togglePlayPause();
    await facade.seek(const Duration(seconds: 3));
    await facade.skipNext();
    await facade.skipPrevious();
    await facade.jumpToQueueIndex(2);
    await facade.removeFromQueue(0);
    await facade.clearUpNext();
    facade.cycleRepeat();
    expect(link.sent, [
      {'op': 'play'},
      {'op': 'pause'},
      {'op': 'seek', 'entry': 2, 'posMs': 3000},
      {'op': 'next', 'entry': 2},
      {'op': 'previous', 'entry': 2},
      {'op': 'jump', 'entry': 3},
      {'op': 'remove', 'entry': 1},
      {'op': 'clearAfter', 'entry': 2},
      {'op': 'setRepeat', 'mode': 'all'},
    ]);
    expect(engine.calls, isEmpty);
  });

  test('a move names the entry it goes after', () async {
    enter();
    await facade.moveInQueue(2, 0);
    await facade.moveInQueue(0, 2);
    expect(link.sent, [
      {'op': 'move', 'entry': 3, 'after': null},
      {'op': 'move', 'entry': 1, 'after': 3},
    ]);
  });

  test('a song played or queued anywhere goes into the Jam by its ref',
      () async {
    enter();
    await facade.playStreamed([song]);
    await facade.addStreamToQueue(song);
    expect(link.wanted.first.ref, isNull, reason: 'the server is asked');
    expect(link.wanted.first.song['title'], 'Nine');
    expect(link.sent, [
      {'op': 'add', 'ref': 'sr_found', 'at': 'now'},
      {'op': 'add', 'ref': 'sr_found', 'at': 'end', 'queued': false},
    ]);
    link.refs = null;
    await facade.addStreamToQueue(song);
    expect(link.sent, hasLength(2));
    expect(link.said.single, contains('Could not add'));
  });

  test(
      'a song a person adds says so, and a list still arriving does not (H-phone-9)',
      () async {
    enter();
    // The fake link names every song `sr_found`.
    final row = trackRow('sr_row').copyWith(isRef: true);
    expect(await facade.addToQueue(row), isTrue);
    await facade.playNext(row);
    await facade.appendToSource(row);
    await facade.addStreamToQueue(song);
    expect(link.sent, [
      {'op': 'add', 'ref': 'sr_found', 'at': 'end', 'queued': true},
      {'op': 'add', 'ref': 'sr_found', 'at': 'next'},
      {'op': 'add', 'ref': 'sr_found', 'at': 'end', 'queued': false},
      {'op': 'add', 'ref': 'sr_found', 'at': 'end', 'queued': false},
    ]);
  });

  test('it shows the Jam\'s song, place and list, and the speed stays in step',
      () async {
    enter();
    final shown = facade.snapshot;
    expect((shown.track!.id, shown.track!.title), ('sr_2', 'Song 2'));
    expect(shown.isPlaying, isTrue);
    expect(shown.position, const Duration(seconds: 42));
    expect((shown.queueIndex, shown.queueLength), (1, 3));
    expect(facade.queue.items.map((i) => i.id), ['sr_1', 'sr_2', 'sr_3']);
    await facade.setSpeed(1.5);
    expect(engine.calls, isEmpty);
    expect(link.said.single, contains('speed'));
  });

  test('the lock screen and headset buttons press in the Jam', () async {
    final handler = EncoreAudioHandler()..attach(engine);
    addTearDown(handler.detach);
    handler.driveThrough(facade);
    enter();
    await handler.pause();
    await handler.skipToNext();
    expect(link.sent, [
      {'op': 'pause'},
      {'op': 'next', 'entry': 2},
    ]);
    expect(engine.calls, isEmpty);
    link.inJam = false;
    await handler.pause();
    expect(engine.calls, ['pause']);
  });

  test(
      'on a phone that stayed silent, Play brings it back, from the lock screen too',
      () async {
    enter();
    link.pausedHere = true;
    expect(facade.snapshot.isPlaying, isFalse);
    await facade.play();
    expect(link.resumed, 1);
    expect(link.sent, isEmpty,
        reason: 'the Jam plays already: nothing to tell it');
    enter(playing: false);
    link.pausedHere = true;
    await facade.togglePlayPause();
    expect(link.resumed, 2);
    expect(link.sent, [
      {'op': 'play'}
    ]);
  });

  test('a song of the library that is a ref goes in as it is', () async {
    enter();
    await facade.playTracks([trackRow('sr_row').copyWith(isRef: true)]);
    await facade.addToQueue(trackRow('navi-7'));
    expect([for (final w in link.wanted) w.ref], ['sr_row', null]);
  });

  test('adding says whether the Jam took the song', () async {
    enter();
    expect(await facade.addToQueue(trackRow('navi-7')), isTrue);
    link.takes = false;
    expect(await facade.addToQueue(trackRow('navi-7')), isFalse);
    expect(await facade.playNext(trackRow('navi-7')), isFalse);
    link.refs = null;
    expect(await facade.addToQueue(trackRow('navi-7')), isFalse);
    expect(engine.calls, isEmpty);
  });

  test(
      'an empty Jam shows no song at all, and its buttons press in the Jam, never the phone\'s own player',
      () async {
    link
      ..inJam = true
      ..jam = snapshot(entries: const []);
    final shown = facade.snapshot;
    expect(shown.track, isNull, reason: 'no old song is shown as the Jam\'s');
    expect(shown.sourceName, 'Jam');
    expect(facade.queue.items, isEmpty);
    expect(facade.queue.currentIndex, -1);

    await facade.play();
    await facade.togglePlayPause();
    await facade.skipNext();
    await facade.skipPrevious();
    await facade.seek(const Duration(seconds: 5));
    await facade.jumpToQueueIndex(0);
    await facade.removeFromQueue(0);

    expect(engine.calls, isEmpty,
        reason: 'nothing of the phone\'s own music is touched');
    expect(
        link.sent,
        [
          {'op': 'play'},
          {'op': 'play'},
        ],
        reason: 'next, previous and a seek have no song to act on');
  });

  test(
      'the lock screen of an empty Jam shows nothing and its Play presses in the Jam',
      () async {
    link
      ..inJam = true
      ..jam = snapshot(entries: const []);
    final handler = EncoreAudioHandler()..attach(engine);
    addTearDown(handler.detach);
    handler.driveThrough(facade);

    expect(handler.mediaItem.valueOrNull, isNull);
    expect(
        handler.playbackState.value.processingState, AudioProcessingState.idle);
    await handler.play();
    expect(link.sent, [
      {'op': 'play'}
    ]);
    expect(engine.calls, isEmpty);
  });
}
