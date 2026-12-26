import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../app/providers.dart';
import '../../core/logger.dart';
import '../../core/result.dart';
import '../../data/encore/encore_device.dart';
import '../../design/tokens.dart';
import '../settings/sign_out.dart';

/// Whether the server refuses this phone's login, and whether the person has just tried to do something because of it.
class LoginState {
  const LoginState(
      {this.rejected = false,
      this.signedOut = false,
      this.prompts = 0,
      this.lockedSentence});

  /// The server did not accept the saved password (it was changed, or the account is gone).
  final bool rejected;

  /// The server ended this phone's own sign-in (signed out from another device, or by the Host). The password may be fine,
  /// so a sync that still works with it does not clear this: only signing in again does.
  final bool signedOut;

  /// Counts the times an action the person took failed for that reason: each one opens the sign-in prompt once.
  final int prompts;

  /// The server's own sentence when the account is locked (it says how to be unlocked), kept word for word; null when the
  /// refusal was something else. It is shown instead of our words about the password, which would be false.
  final String? lockedSentence;

  bool get needsSignIn => rejected || signedOut;

  LoginState copyWith(
          {bool? rejected,
          bool? signedOut,
          int? prompts,
          String? lockedSentence,
          bool clearLockedSentence = false}) =>
      LoginState(
          rejected: rejected ?? this.rejected,
          signedOut: signedOut ?? this.signedOut,
          prompts: prompts ?? this.prompts,
          lockedSentence: clearLockedSentence
              ? null
              : (lockedSentence ?? this.lockedSentence));
}

/// The one place that knows the login stopped working (P2-18, E23). Before it, a changed password showed Home with "Synced 3 d
/// ago" and no prompt, a song row said "the instant-play service did not accept ...", and the only way out was Sign out, which
/// deleted every download. Now every part of the app that is refused says so here, and the person sees one state: sign in again.
class LoginProblem extends Notifier<LoginState> {
  @override
  LoginState build() {
    ref.listen(syncStatusProvider, (previous, next) {
      final status = next.value;
      if (status == null) return;
      final failure = status.lastFailure;
      if (failure is AuthFailure) {
        state = state.copyWith(
            rejected: true,
            lockedSentence: failure.locked ? failure.message : null,
            clearLockedSentence: !failure.locked);
      } else if (status.lastSuccessAt != null &&
          status.lastSuccessAt != previous?.value?.lastSuccessAt) {
        state = state.copyWith(rejected: false, clearLockedSentence: true);
      }
    });
    final failure = ref.read(syncStatusProvider).value?.lastFailure;
    return LoginState(
        rejected: failure is AuthFailure,
        lockedSentence:
            failure is AuthFailure && failure.locked ? failure.message : null);
  }

  /// Something was refused for this reason. [fromAction]: the person was doing it (a song they tapped), so the prompt opens.
  void rejected({bool fromAction = false}) {
    state = state.copyWith(
      rejected: true,
      prompts: fromAction ? state.prompts + 1 : state.prompts,
    );
  }

  /// The server ended this phone's own sign-in: the prompt opens and says so.
  void signedOutByServer() =>
      state = state.copyWith(signedOut: true, prompts: state.prompts + 1);

  /// The password was accepted.
  void accepted() => state = state.copyWith(
      rejected: false, signedOut: false, clearLockedSentence: true);
}

final loginProblemProvider =
    NotifierProvider<LoginProblem, LoginState>(LoginProblem.new);

/// A quiet card on Home while the login is refused (never a sentence on a row).
class LoginProblemBanner extends ConsumerWidget {
  const LoginProblemBanner({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    if (!ref.watch(loginProblemProvider.select((s) => s.needsSignIn))) {
      return const SizedBox.shrink();
    }
    final signedOut =
        ref.watch(loginProblemProvider.select((s) => s.signedOut));
    final lockedSentence =
        ref.watch(loginProblemProvider.select((s) => s.lockedSentence));
    final c = context.colors;
    return Padding(
      padding: const EdgeInsets.fromLTRB(
          Space.gutter, Space.sm, Space.gutter, Space.sm),
      child: Material(
        key: const Key('login-problem-banner'),
        color: c.surfaceHigh,
        borderRadius: BorderRadius.circular(Radii.card),
        child: InkWell(
          borderRadius: BorderRadius.circular(Radii.card),
          onTap: () => context.push('/sign-in-again'),
          child: Padding(
            padding: const EdgeInsets.all(Space.md),
            child: Row(
              children: [
                Icon(Icons.lock_outline_rounded, color: c.accent),
                const SizedBox(width: Space.md),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('Sign in again',
                          style: context.text.titleMedium
                              ?.copyWith(fontWeight: FontWeight.w700)),
                      Text(
                        '${signedOut ? 'This phone was signed out of your server.' : lockedSentence ?? 'Your server did not accept the saved password.'} '
                        'Your music, downloads and playlists on this phone are kept.',
                        style: context.text.bodyMedium
                            ?.copyWith(color: c.onBgMuted),
                      ),
                    ],
                  ),
                ),
                const Icon(Icons.chevron_right_rounded),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// The new password, nothing else: the account, the library, the downloads and the queue stay as they are.
class SignInAgainScreen extends ConsumerStatefulWidget {
  const SignInAgainScreen({super.key});

  @override
  ConsumerState<SignInAgainScreen> createState() => _SignInAgainScreenState();
}

class _SignInAgainScreenState extends ConsumerState<SignInAgainScreen> {
  final _password = TextEditingController();
  bool _busy = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    // The button follows the field: dimmed while the password is empty (Enter goes
    // through _signIn, which does nothing then).
    _password.addListener(_onPasswordChanged);
  }

  void _onPasswordChanged() => setState(() {});

  @override
  void dispose() {
    _password.removeListener(_onPasswordChanged);
    _password.dispose();
    super.dispose();
  }

  Future<void> _signIn() async {
    final server = ref.read(activeServerProvider).value;
    if (server == null || _password.text.isEmpty) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final result = await ref
          .read(serverSetupServiceProvider)
          .replacePassword(server, _password.text);
      if (!mounted) return;
      switch (result) {
        case Err(:final failure):
          setState(() {
            _error = switch (failure) {
              // The server's own sentence (a locked account says how to be unlocked): shown as it is.
              AuthFailure(:final locked, :final message) when locked => message,
              AuthFailure() =>
                'That password was not accepted. Check it and try again.',
              NetworkFailure() =>
                'Cannot reach your server right now. Check your connection and try again.',
              _ => failure.message,
            };
          });
        case Ok():
          // A device key the server ended is dropped with the password just accepted: the next session makes a new one,
          // and until then nothing signs in by itself. A key that was not ended is kept: a changed password does not end it,
          // and dropping it would leave a second, forgotten device in the person's list.
          if (!ref.read(tokenOnlyProvider) &&
              ref.read(loginProblemProvider).signedOut) {
            await ref
                .read(credentialStoreProvider)
                .deleteSecret(EncoreDevice.secretKey(server.id));
          }
          // A new session with the new password; the old data is untouched and syncs again at once.
          ref.invalidate(sessionProvider);
          ref.read(loginProblemProvider.notifier).accepted();
          // In a browser the page stands alone (the router put it there), so there is nothing to go back to.
          if (mounted) context.canPop() ? context.pop() : context.go('/home');
      }
    } on Object catch (error) {
      // One plain sentence, never the exception; the password typed stays in
      // the field so the person can just press Sign in again.
      Log.warn('auth', 'signing in again failed', error);
      if (mounted) {
        setState(
            () => _error = 'Something went wrong while signing in. Try again.');
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final server = ref.watch(activeServerProvider).value;
    final signedOut =
        ref.watch(loginProblemProvider.select((s) => s.signedOut));
    final lockedSentence =
        ref.watch(loginProblemProvider.select((s) => s.lockedSentence));
    return Scaffold(
      appBar: AppBar(title: const Text('Sign in again')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(Space.xl),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                ref.watch(tokenOnlyProvider)
                    ? 'Enter your password to use ${server?.name ?? 'your server'} here. A browser is signed out when its tab is '
                        'closed, and after a while.'
                    : signedOut
                        ? 'This phone was signed out of ${server?.name ?? 'your server'}. '
                            'It was ended from another device, or by whoever runs the server.'
                        : lockedSentence ??
                            (server == null
                                ? 'Your server did not accept the saved password.'
                                : '${server.name} did not accept the saved password.'),
                style: context.text.bodyLarge,
              ),
              const SizedBox(height: Space.sm),
              Text(
                ref.watch(tokenOnlyProvider)
                    ? 'Your music, playlists and the song you were listening to stay as they are.'
                    : '${signedOut ? 'Enter your password to use it here again. ' : ''}'
                        'Your music, playlists, downloads and the song you were listening to stay as they are.',
                style: context.text.bodyMedium?.copyWith(color: c.onBgMuted),
              ),
              const SizedBox(height: Space.xl),
              if (server != null)
                InputDecorator(
                  decoration: const InputDecoration(labelText: 'Username'),
                  child: Text(server.username, style: context.text.bodyLarge),
                ),
              const SizedBox(height: Space.md),
              TextField(
                key: const Key('sign-in-again-password'),
                controller: _password,
                obscureText: true,
                autofocus: true,
                enabled: !_busy,
                textInputAction: TextInputAction.done,
                onSubmitted: (_) => _signIn(),
                decoration: InputDecoration(
                  labelText: 'Password',
                  errorText: _error,
                  errorMaxLines: 3,
                ),
              ),
              const SizedBox(height: Space.lg),
              FilledButton(
                onPressed: (_busy || _password.text.isEmpty) ? null : _signIn,
                child: _busy
                    ? const SizedBox.square(
                        dimension: 20,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Text('Sign in'),
              ),
              const SizedBox(height: Space.xl),
              TextButton(
                onPressed: _busy ? null : () => confirmAndSignOut(context, ref),
                child: const Text('Use a different account'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
