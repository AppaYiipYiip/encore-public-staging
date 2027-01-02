import 'dart:math';

import 'package:flutter/material.dart';

/// The one way a bottom sheet is shown (P1-12, E11-E13).
///
/// A sheet left to the platform defaults reaches the bottom edge of the screen, and with the three navigation buttons (or the
/// gesture bar, or the keyboard) the last row sat under them: tappable, but not reachable. This sheet keeps its content clear of the
/// system bars at the bottom, lifts it above the keyboard, and shows the drag handle.
///
/// It is always drawn over the whole app (the root navigator): one opened from inside a tab otherwise ends where the mini player
/// begins, and what did not fit was painted under the mini player and the tab bar. **What can be taller than the screen scrolls.**
Future<T?> showEncoreSheet<T>({
  required BuildContext context,
  required WidgetBuilder builder,
  bool showDragHandle = true,
}) {
  return showModalBottomSheet<T>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    showDragHandle: showDragHandle,
    useRootNavigator: true,
    builder: (sheet) => _SheetFrame(child: builder(sheet)),
  );
}

/// A menu of actions (a song's, a playlist's): it opens no more than half the screen high and is pulled up for the rest, and is never
/// taller than its lines. [builder] gives the lines, without a scroll view of their own.
Future<T?> showEncoreMenu<T>({
  required BuildContext context,
  required WidgetBuilder builder,
}) =>
    showEncoreSheet<T>(
      context: context,
      builder: (sheet) => _PulledMenu(child: builder(sheet)),
    );

/// Keeps what is inside clear of the bottom system bar and the keyboard.
class _SheetFrame extends StatelessWidget {
  const _SheetFrame({required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: EdgeInsets.only(bottom: MediaQuery.viewInsetsOf(context).bottom),
      child: SafeArea(top: false, child: child),
    );
  }
}

class _PulledMenu extends StatefulWidget {
  const _PulledMenu({required this.child});

  final Widget child;

  @override
  State<_PulledMenu> createState() => _PulledMenuState();
}

class _PulledMenuState extends State<_PulledMenu> {
  final _lines = GlobalKey();

  /// The height of all the lines, once they have been laid out (they change: a line can arrive after the menu opened).
  double? _height;

  void _measure() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      final height = _lines.currentContext?.size?.height;
      if (height != null && height != _height) {
        setState(() => _height = height);
      }
    });
  }

  @override
  void initState() {
    super.initState();
    _measure();
  }

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(builder: (context, room) {
      final height = _height;
      final all = height == null || !room.hasBoundedHeight
          ? 1.0
          : (height / room.maxHeight).clamp(0.1, 1.0);
      final first = min(0.5, all);
      return DraggableScrollableSheet(
        expand: false,
        initialChildSize: first,
        minChildSize: first / 2,
        maxChildSize: all,
        builder: (context, controller) => SingleChildScrollView(
          controller: controller,
          child: NotificationListener<SizeChangedLayoutNotification>(
            onNotification: (_) {
              _measure();
              return true;
            },
            child: SizeChangedLayoutNotifier(
              child: KeyedSubtree(key: _lines, child: widget.child),
            ),
          ),
        ),
      );
    });
  }
}
