import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../app/providers.dart';
import '../../core/result.dart';
import '../../data/sync/sync_scheduler.dart';
import '../../design/tokens.dart';
import '../auth/login_problem.dart';
import '../providers.dart';
import '../settings/diagnostics_screen.dart';

/// The phone's own count of songs failed and there is no earlier answer: only then may a screen say it cannot read its music.
/// (A later failure keeps the last count, and the songs on screen.)
bool libraryUnreadable(AsyncValue<int> count) =>
    count.hasError && count.value == null;

/// The spinner while the phone counts its songs. A count that never answers gets a sentence and a button (REQ-ONB-10).
class LibraryCounting extends ConsumerStatefulWidget {
  const LibraryCounting({super.key});

  @override
  ConsumerState<LibraryCounting> createState() => _LibraryCountingState();
}

class _LibraryCountingState extends ConsumerState<LibraryCounting> {
  Timer? _timer;
  bool _slow = false;

  @override
  void initState() {
    super.initState();
    _wait();
  }

  void _wait() {
    _timer?.cancel();
    _timer = Timer(LibraryWayOut.patience, () => setState(() => _slow = true));
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const CircularProgressIndicator(),
          if (_slow) ...[
            const SizedBox(height: Space.lg),
            Text('Still reading the music saved on this phone',
                style: context.text.bodyMedium, textAlign: TextAlign.center),
            const SizedBox(height: Space.lg),
            FilledButton(
              onPressed: () {
                ref.invalidate(trackCountProvider);
                setState(() => _slow = false);
                _wait();
              },
              child: const Text('Try again'),
            ),
          ],
        ],
      ),
    );
  }
}

/// What the buttons ask to sync: the signed-in session's scheduler, when there is one.
final librarySchedulerProvider = Provider<SyncScheduler?>(
    (ref) => ref.watch(sessionProvider).value?.scheduler);

/// The one button that fits a library with nothing to show (REQ-ONB-10): Home and Your Library offer the same one.
///
/// Nothing here deletes anything: an unreadable copy on the phone is read again, never thrown away (it holds the downloads
/// and the edits that were not sent yet).
class LibraryWayOut extends ConsumerStatefulWidget {
  const LibraryWayOut(
      {super.key, required this.load, required this.unreadable});

  final LibraryLoad load;

  /// The screen says it cannot read its music: only true when it has nothing to show (see [libraryUnreadable]).
  final bool unreadable;

  /// How long a load may run before a button is offered with its sentence.
  static const patience = Duration(seconds: 3);

  @override
  ConsumerState<LibraryWayOut> createState() => _LibraryWayOutState();
}

class _LibraryWayOutState extends ConsumerState<LibraryWayOut> {
  Timer? _timer;
  bool _slow = false;

  @override
  void initState() {
    super.initState();
    _wait();
  }

  @override
  void didUpdateWidget(LibraryWayOut old) {
    super.didUpdateWidget(old);
    if (old.load != widget.load) _wait();
  }

  void _wait() {
    _timer?.cancel();
    _slow = false;
    if (widget.load != LibraryLoad.underWay) return;
    _timer = Timer(LibraryWayOut.patience, () => setState(() => _slow = true));
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  void _sync() => ref.read(librarySchedulerProvider)?.requestSync(force: false);

  @override
  Widget build(BuildContext context) {
    final unreadable = widget.unreadable;
    final session = ref.watch(sessionProvider);
    final account = ref.watch(activeServerProvider);
    // A refused or missing login is not something to try again: the server counts wrong guesses and then locks everyone out.
    final signIn =
        ref.watch(loginProblemProvider.select((s) => s.needsSignIn)) ||
            ref.watch(syncStatusProvider).value?.lastFailure is AuthFailure ||
            (!account.hasError &&
                account.value != null &&
                !session.isLoading &&
                session.hasValue &&
                session.value == null);

    final String label;
    final VoidCallback onPressed;
    if (unreadable) {
      label = 'Try again';
      onPressed = () {
        ref.invalidate(trackCountProvider);
        _sync();
      };
    } else if (widget.load == LibraryLoad.answered) {
      return const SizedBox.shrink();
    } else if (signIn) {
      label = 'Sign in';
      onPressed = () => context.push('/sign-in-again');
    } else if (widget.load == LibraryLoad.underWay) {
      if (!_slow) return const SizedBox.shrink();
      label = 'Try again';
      onPressed = _sync;
    } else if (widget.load == LibraryLoad.unreachable) {
      label = 'Check your server';
      onPressed = _sync;
    } else {
      label = 'Try again';
      onPressed = () {
        // The account or its session could not be read: read both again.
        if (account.hasError || ref.read(librarySchedulerProvider) == null) {
          ref.invalidate(activeServerProvider);
          ref.invalidate(sessionProvider);
        } else {
          _sync();
        }
      };
    }
    return Padding(
      padding: const EdgeInsets.only(top: Space.lg),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          FilledButton(onPressed: onPressed, child: Text(label)),
          if (unreadable)
            TextButton(
              onPressed: () => Navigator.of(context).push(
                  MaterialPageRoute<void>(
                      builder: (_) => const DiagnosticsScreen())),
              child: const Text('Details'),
            ),
        ],
      ),
    );
  }
}
