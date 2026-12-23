import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'providers.dart';
import 'session.dart';

/// Which kind of server the phone is talking to (P1-17, AUDIT B-17): the ONE answer every screen and provider that words itself or offers
/// something by kind reads, instead of asking the session, the instant-play backend or the old request portal.
enum ServerKind {
  /// Not known yet: the session is still being built, or the phone has not yet found out whether the server is an Encore server (the first
  /// minutes after a sign-in, or a server that did not answer definitely, AUDIT B-78). A tap on a catalogue song WAITS for this to end
  /// instead of giving up (D-24); nothing that is only for one kind is offered.
  detecting,

  /// A plain music server (the phone KNOWS it is not an Encore server), or no server at all: nothing that needs an Encore server is offered.
  plain,

  /// An Encore server and this phone has been moved over to it: songs are references the server plays itself, playing does not save, there is
  /// no helper service to find.
  encore,
}

/// The kind of the signed-in server, from the session (`ServerSession.encoreApi` is the one fact it is made of: non-null exactly when the kind is
/// [ServerKind.encore]; the mode behind it is private to the session).
/// A session that has never been built, or failed to build, is not known. **While the session is being REBUILT (the addresses were edited, the phone
/// was just moved onto an Encore server) the kind of the session it holds is kept**: the words of Home, the catalogue and Your server must not
/// flicker to "not an Encore server" for the moment of a reload. Tests replace it with `serverKindProvider.overrideWithValue(ServerKind.encore)`.
final serverKindProvider =
    Provider<ServerKind>((ref) => ref.watch(_serverKindStateProvider));

/// The kind kept across rebuilds (see [ServerKindNotifier]). Behind [serverKindProvider] so that a test can still replace the whole
/// answer with one value.
final _serverKindStateProvider =
    NotifierProvider<ServerKindNotifier, ServerKind>(ServerKindNotifier.new);

/// Keeps the last kind the session said, and follows the session it can actually use.
///
/// While a session is being REBUILT (the addresses were edited, the phone was just moved onto an Encore server), [sessionProvider] still
/// holds the OLD session as its previous value - and it has already disposed it. That session's `detecting` notifier is gone: adding a
/// listener to it throws ("used after being disposed"), which took the lyrics repository with it. So while the rebuild runs, the held
/// session is neither read nor listened to, and the last kind is kept here (the screens do not flicker). A listener that was put on an
/// earlier session is removed when the session is replaced, and removing one is allowed even on a disposed notifier.
class ServerKindNotifier extends Notifier<ServerKind> {
  /// The session whose `detecting` notifier this holds a listener on, and that listener.
  ServerSession? _listened;
  void Function()? _changed;

  @override
  ServerKind build() {
    // What the screens were last told: kept across a rebuild of the session.
    final kept = stateOrNull ?? ServerKind.detecting;
    ref.listen(sessionProvider, (_, next) {
      final kind = _follow(next);
      if (kind != null) state = kind;
    });
    ref.onDispose(_stopListening);
    return _follow(ref.read(sessionProvider)) ?? kept;
  }

  /// The kind [async]'s session says, or `null` while it is being rebuilt: the session held then is the one being replaced,
  /// and may already be disposed, so nothing of it is read or listened to.
  ServerKind? _follow(AsyncValue<ServerSession?> async) {
    if (async.isLoading) return null;
    final session = async.value;
    if (session == null) {
      _listenTo(null);
      return async.hasValue ? ServerKind.plain : ServerKind.detecting;
    }
    _listenTo(session);
    return _kindOf(session);
  }

  static ServerKind _kindOf(ServerSession session) {
    if (session.encoreApi != null) return ServerKind.encore;
    return session.detecting.value ? ServerKind.detecting : ServerKind.plain;
  }

  void _listenTo(ServerSession? session) {
    if (identical(session, _listened)) return;
    _stopListening();
    _listened = session;
    if (session == null) return;
    void changed() {
      if (identical(_listened, session)) state = _kindOf(session);
    }

    _changed = changed;
    session.detecting.addListener(changed);
  }

  void _stopListening() {
    final session = _listened;
    final changed = _changed;
    _listened = null;
    _changed = null;
    if (session != null && changed != null) {
      session.detecting.removeListener(changed);
    }
  }
}
