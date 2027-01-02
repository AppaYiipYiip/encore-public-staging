import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../app/providers.dart';
import '../../core/logger.dart';
import '../../core/result.dart';
import '../../core/server_name.dart';
import '../../data/auth/server_setup_service.dart';
import '../../data/people/people_join_client.dart';
import '../../data/sync/endpoint_resolver.dart';
import '../../data/sync/server_identity.dart';
import '../../design/tokens.dart';
import '../../domain/invite_link.dart';
import '../../domain/new_account_rules.dart';
import '../common/certificate_words.dart';
import '../people/people_providers.dart';

/// Joining a server somebody invited the person to (docs/39 F3): the invitation
/// link is read by the app, the person chooses a username and a password once,
/// and is signed in. No browser, no second link, no second password screen.
class JoinScreen extends ConsumerStatefulWidget {
  const JoinScreen({super.key, required this.link});

  final InviteLink link;

  @override
  ConsumerState<JoinScreen> createState() => _JoinScreenState();
}

/// How long to wait between the automatic tries to reach the server for an invitation. A phone that has just changed from Wi-Fi to mobile
/// data (or back) often has no usable network for a few seconds when the link is tapped; trying again by itself spares the person a failure
/// screen on the very first minute. Only the look at the invitation is repeated: making the account is never retried by itself, because the
/// server may already have made it.
final joinRetryDelaysProvider = Provider<List<Duration>>(
  (ref) =>
      const [Duration(seconds: 2), Duration(seconds: 4), Duration(seconds: 8)],
);

/// Capital letters are made small as they are typed: the first letter of a
/// name is a capital on most keyboards, and the server takes lower case only.
final _lowerCase = TextInputFormatter.withFunction(
  (before, after) => after.copyWith(text: after.text.toLowerCase()),
);

class _JoinScreenState extends ConsumerState<JoinScreen> {
  final _user = TextEditingController();
  final _password = TextEditingController();
  final _formKey = GlobalKey<FormState>();

  InvitationInfo? _info;

  /// The invitation as it is used: on its home address when the other one does not answer.
  late InviteLink _link = widget.link;
  AppFailure? _problem;
  bool _checking = true;
  bool _reaching = false;
  bool _busy = false;
  bool _obscure = true;
  String? _step;
  String? _error;

  /// The key the address proved when it was asked who it is; `null` for a server that has none.
  String? _provenId;

  /// The account this form already made: a retry after a late failure (signing in, saving the server) finishes the sign-in
  /// instead of using the invitation again, which the server has already used up. The name and password fields are locked
  /// from then on: they are that account's, and an edit would be silently ignored.
  JoinedAccount? _made;

  /// The saved server of [_made]: a retry must not save a second one.
  int? _savedServerId;

  @override
  void initState() {
    super.initState();
    _check();
  }

  @override
  void dispose() {
    _user.dispose();
    _password.dispose();
    super.dispose();
  }

  /// Asks the address who it is, with nothing secret in the question, and only then what the invitation says. A link that names a key is
  /// trusted for a server that proves that key and for nothing else: the password the new person chooses is never sent to anything
  /// that merely answers at the address (docs/11 ADR-R40).
  Future<Result<InvitationInfo>> _ask() async {
    final probe = ref.read(serverIdentityProbeProvider);
    var link = widget.link;
    var proof = await probe.check(link.server, expectedId: link.serverId);
    final home = link.home;
    // The other address, only for a server that proves the key the link names.
    if (proof.verdict == EndpointVerdict.unreachable &&
        home != null &&
        link.serverId != null) {
      final there = await probe.check(home, expectedId: link.serverId);
      if (there.verdict == EndpointVerdict.verified) {
        link = link.at(home);
        proof = there;
      }
    }
    _link = link;
    switch (proof.verdict) {
      case EndpointVerdict.wrongKey:
        return const Result.err(ServerFailure(
            'This is not the server that invited you. Ask for a new invitation.'));
      case EndpointVerdict.unreachable:
        return Result.err(NetworkFailure('Cannot reach the server',
            cause: proof.certificate));
      case EndpointVerdict.verified:
        _provenId = proof.serverId;
      case EndpointVerdict.legacy:
        _provenId = null;
    }
    return ref.read(peopleJoinClientProvider).info(_link);
  }

  Future<void> _check() async {
    setState(() {
      _checking = true;
      _reaching = false;
      _problem = null;
    });
    final delays = ref.read(joinRetryDelaysProvider);
    try {
      var result = await _ask();
      for (final pause in delays) {
        if (!mounted) return;
        if (result case Err(:final failure) when failure is NetworkFailure) {
          setState(() => _reaching = true);
          await Future<void>.delayed(pause);
          if (!mounted) return;
          result = await _ask();
        } else {
          break;
        }
      }
      if (!mounted) return;
      setState(() {
        _checking = false;
        _reaching = false;
        switch (result) {
          case Ok(:final value):
            _info = value;
          case Err(:final failure):
            _problem = failure;
        }
      });
    } on Object catch (error) {
      // The look itself can fail (a broken answer, an address that is not a
      // server): never leave the person on a spinner for ever.
      Log.warn('join', 'the invitation look failed', error);
      if (!mounted) return;
      setState(() {
        _checking = false;
        _reaching = false;
        _problem = const UnexpectedFailure('Something went wrong. Try again.');
      });
    }
  }

  Future<void> _join() async {
    if (!_formKey.currentState!.validate()) return;
    final name = suggestUsername(_user.text);
    final password = _password.text;
    setState(() {
      _busy = true;
      _error = null;
      _step = 'Making your account…';
    });

    try {
      var account = _made;
      if (account == null) {
        final joined = await ref
            .read(peopleJoinClientProvider)
            .redeem(_link, username: name, password: password);
        if (!mounted) return;
        if (joined case Err(:final failure)) {
          setState(() {
            _step = null;
            _error = failure.message;
          });
          return;
        }
        account = (joined as Ok<JoinedAccount>).value;
        // The invitation is used up from here on: what is left must be finished, not asked for again.
        _made = account;
      }
      final accountName = account.username;
      if (_savedServerId == null) {
        setState(() => _step = 'Signing you in…');
        final address = ServerSetupService.normalizeUrl(
              '${account.address ?? _info?.address ?? _link.server}',
            ) ??
            _link.server;
        final endpoints = _addresses(address);
        final service = ref.read(serverSetupServiceProvider);
        final checked = await service.check(
          endpoints: endpoints,
          username: accountName,
          password: password,
          expectedId: widget.link.serverId ?? _provenId,
        );
        if (!mounted) return;
        switch (checked) {
          case Err(:final failure):
            // The account exists (the invitation is used): say how to go on. A locked
            // account is told by the server's own sentence, which says what to do.
            setState(() {
              _step = null;
              _error = switch (failure) {
                AuthFailure(:final locked, :final message) when locked =>
                  message,
                _ => 'Your account "$accountName" is made, but signing '
                    'in did not work just now. Tap "I already have an account" and '
                    'sign in with the name and password you just chose.',
              };
            });
            return;
          case Ok(:final value):
            _savedServerId = await service.save(
              name: _info?.serverName.isNotEmpty == true
                  ? _info!.serverName
                  : defaultServerName,
              endpoints: endpoints,
              username: accountName,
              password: password,
              ping: value.ping,
              serverId: value.serverId ?? _provenId,
              // Kept with the profile: the server made this phone a device while it made the account, and a failure
              // must leave neither a half-saved server nor a lost device key.
              deviceToken: account.deviceToken,
              deviceId: account.deviceId,
            );
        }
      }
      // On a device that already had somebody, the new person is the one listening now.
      if (mounted) context.go('/home');
    } on Object catch (error) {
      // One plain sentence, never the exception; the name and password typed
      // stay in the form so the person can just press Join again.
      Log.warn('join', 'joining failed', error);
      if (mounted) {
        setState(() {
          _step = null;
          _error = 'Something went wrong while joining. Try again.';
        });
      }
    } finally {
      if (mounted) {
        setState(() {
          _busy = false;
          _step = null;
        });
      }
    }
  }

  /// What is saved for the new account: every address the invitation carried (home first), so that the phone works at home and away
  /// with nothing typed (REQ-ONB-15). A browser keeps to the page's own address.
  List<ServerEndpoint> _addresses(Uri used) {
    final home = widget.link.home;
    final all = [
      if (home != null && !kIsWeb) ...[
        ServerEndpoint(label: 'Home', url: home),
        ServerEndpoint(
            label: 'Away',
            url: ServerSetupService.normalizeUrl('${widget.link.server}') ??
                widget.link.server),
      ],
    ];
    if (!all.any((e) => e.url.origin == used.origin)) {
      all.add(ServerEndpoint(
          label: ServerSetupService.firstAddressLabel(used), url: used));
    }
    return all;
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(Space.xl),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: _checking
                  ? _Waiting(
                      text: _reaching
                          ? 'Reaching the server…'
                          : 'Checking your invitation…',
                      color: c.accent)
                  : _info == null
                      ? _Unusable(
                          failure: _problem,
                          onRetry: _problem is NetworkFailure ? _check : null,
                        )
                      : _form(context),
            ),
          ),
        ),
      ),
    );
  }

  Widget _form(BuildContext context) {
    final c = context.colors;
    final info = _info!;
    final who = info.inviter.isEmpty ? 'Somebody' : info.inviter;
    final where = info.serverName.isEmpty ? 'this server' : info.serverName;
    return Form(
      key: _formKey,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Icon(Icons.graphic_eq_rounded, size: 48, color: c.accent),
          const SizedBox(height: Space.lg),
          Text('Join $where', style: context.text.headlineMedium),
          const SizedBox(height: Space.xs),
          Text(
            '$who invited you. Choose a username and a password: that is all.',
            style: context.text.titleMedium,
          ),
          const SizedBox(height: Space.xl),
          TextFormField(
            controller: _user,
            enabled: !_busy && _made == null,
            autocorrect: false,
            enableSuggestions: false,
            textInputAction: TextInputAction.next,
            inputFormatters: [_lowerCase],
            autofillHints: const [AutofillHints.newUsername],
            decoration: const InputDecoration(
              labelText: 'Username',
              helperText: 'Letters and digits, no capitals or spaces',
            ),
            validator: (v) => checkNewUsername(suggestUsername(v ?? '')),
          ),
          const SizedBox(height: Space.md),
          TextFormField(
            controller: _password,
            enabled: !_busy && _made == null,
            obscureText: _obscure,
            autofillHints: const [AutofillHints.newPassword],
            decoration: InputDecoration(
              labelText: 'Password',
              helperText: 'At least 8 characters',
              suffixIcon: IconButton(
                tooltip: _obscure ? 'Show password' : 'Hide password',
                icon: Icon(_obscure
                    ? Icons.visibility_outlined
                    : Icons.visibility_off_outlined),
                onPressed: () => setState(() => _obscure = !_obscure),
              ),
            ),
            validator: (v) => checkNewPassword(v ?? ''),
            onFieldSubmitted: (_) => _join(),
          ),
          const SizedBox(height: Space.xl),
          if (_error != null)
            Padding(
              padding: const EdgeInsets.only(bottom: Space.lg),
              child: Text(_error!,
                  style: context.text.bodyMedium?.copyWith(color: c.danger)),
            ),
          FilledButton(
            onPressed: _busy ? null : _join,
            style:
                FilledButton.styleFrom(minimumSize: const Size.fromHeight(52)),
            child: _busy
                ? Row(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      const SizedBox.square(
                        dimension: 18,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      ),
                      const SizedBox(width: Space.md),
                      Flexible(
                        child: Text(_step ?? 'Joining…',
                            overflow: TextOverflow.ellipsis),
                      ),
                    ],
                  )
                : const Text('Join'),
          ),
          const SizedBox(height: Space.sm),
          TextButton(
            onPressed: _busy ? null : () => context.go('/onboarding'),
            child: const Text('I already have an account'),
          ),
        ],
      ),
    );
  }
}

class _Waiting extends StatelessWidget {
  const _Waiting({required this.text, required this.color});

  final String text;
  final Color color;

  @override
  Widget build(BuildContext context) => Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.graphic_eq_rounded, size: 48, color: color),
          const SizedBox(height: Space.lg),
          const SizedBox.square(
            dimension: 22,
            child: CircularProgressIndicator(strokeWidth: 2),
          ),
          const SizedBox(height: Space.md),
          Text(text, style: context.text.bodyMedium),
        ],
      );
}

/// The invitation cannot be used: said in the words of whoever knows why, with
/// the way on.
class _Unusable extends StatelessWidget {
  const _Unusable({required this.failure, required this.onRetry});

  final AppFailure? failure;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Icon(Icons.link_off_rounded, size: 48, color: c.accent),
        const SizedBox(height: Space.lg),
        Text('This invitation did not open',
            style: context.text.headlineMedium),
        const SizedBox(height: Space.md),
        Text(
            certificateWords(failure) ??
                failure?.message ??
                'Something went wrong.',
            style: context.text.bodyLarge),
        const SizedBox(height: Space.xl),
        if (onRetry != null)
          FilledButton(
            onPressed: onRetry,
            style:
                FilledButton.styleFrom(minimumSize: const Size.fromHeight(52)),
            child: const Text('Try again'),
          ),
        TextButton(
          onPressed: () => context.go('/onboarding'),
          child: const Text('I already have an account'),
        ),
      ],
    );
  }
}
