import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

/// Phones stay upright outside the full player, whose route temporarily allows
/// landscape. A screen whose shorter side is 600 dp or more turns freely.
class OrientationPolicy extends StatefulWidget {
  const OrientationPolicy({super.key, required this.child});

  final Widget child;

  @override
  State<OrientationPolicy> createState() => _OrientationPolicyState();
}

/// Temporarily lets a phone rotate while the full player is the active route.
/// Leaving the route restores the app-wide portrait rule.
class PlayerOrientation extends StatefulWidget {
  const PlayerOrientation({super.key, required this.child});

  final Widget child;

  @override
  State<PlayerOrientation> createState() => _PlayerOrientationState();
}

class _PlayerOrientationState extends State<PlayerOrientation> {
  bool _phone = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _phone = MediaQuery.sizeOf(context).shortestSide < 600;
    if (_phone) {
      unawaited(
          SystemChrome.setPreferredOrientations(DeviceOrientation.values));
    }
  }

  @override
  void dispose() {
    if (_phone) {
      unawaited(SystemChrome.setPreferredOrientations(const [
        DeviceOrientation.portraitUp,
        DeviceOrientation.portraitDown,
      ]));
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => widget.child;
}

/// Keeps a phone upright while a full-screen route, such as lyrics, covers the
/// player. Popping it restores the player's rotation allowance.
class PortraitRouteOrientation extends StatefulWidget {
  const PortraitRouteOrientation({super.key, required this.child});

  final Widget child;

  @override
  State<PortraitRouteOrientation> createState() =>
      _PortraitRouteOrientationState();
}

class _PortraitRouteOrientationState extends State<PortraitRouteOrientation> {
  bool _phone = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _phone = MediaQuery.sizeOf(context).shortestSide < 600;
    if (_phone) {
      unawaited(SystemChrome.setPreferredOrientations(const [
        DeviceOrientation.portraitUp,
        DeviceOrientation.portraitDown,
      ]));
    }
  }

  @override
  void dispose() {
    if (_phone) {
      unawaited(
          SystemChrome.setPreferredOrientations(DeviceOrientation.values));
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => widget.child;
}

class _OrientationPolicyState extends State<OrientationPolicy> {
  bool? _phone;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final phone = MediaQuery.sizeOf(context).shortestSide < 600;
    if (phone == _phone) return;
    _phone = phone;
    unawaited(SystemChrome.setPreferredOrientations(phone
        ? const [DeviceOrientation.portraitUp, DeviceOrientation.portraitDown]
        : DeviceOrientation.values));
  }

  @override
  Widget build(BuildContext context) => widget.child;
}
