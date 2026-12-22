import 'dart:math' as math;

import 'package:flutter/material.dart';

/// The one place a full-screen page gets the space the phone's bottom system
/// bar takes (REQ-NFR-22, REQ-NFR-26).
///
/// Android 15 and later draw every app edge to edge whether it asks or not:
/// the navigation bar (three buttons, two buttons or the gesture handle) lies
/// over the app's own pixels. A [Scaffold] does not inset its body for that
/// space. The tab shell is fine because its [NavigationBar] does it for
/// itself; the pages pushed over it go through here (the full-screen player
/// and lyrics do not: they draw a tinted background to the bottom edge and
/// keep their content above the bar with their own [SafeArea]):
///
///  * the whole page, lists included, ends above the bar, so nothing is ever
///    drawn under the buttons and the last row can be scrolled into view;
///  * the strip behind the bar is filled with [background], by default the
///    theme's page colour;
///  * the bottom padding is taken out of the [MediaQuery] the page sees, so a
///    [SafeArea] or a [ListView] inside cannot reserve it a second time;
///  * with the keyboard open the bar is behind it ([MediaQueryData.viewInsets]),
///    so nothing is reserved and the [Scaffold] resizes as it always did.
class SystemBarInset extends StatelessWidget {
  const SystemBarInset({super.key, required this.child, this.background});

  final Widget child;

  /// What fills the strip behind the bar. Defaults to the [Scaffold] colour of
  /// the theme, which is what almost every page draws.
  final Color? background;

  /// How much of the bottom belongs to the system bar right now, in logical
  /// pixels: zero when the keyboard covers it, and none on a phone without a
  /// bar.
  static double bottomOf(BuildContext context) {
    final media = MediaQuery.of(context);
    // `padding` is what SafeArea and ListView read, and it is zero while the
    // keyboard is open. `viewPadding` still knows where the bar is when the
    // padding has been consumed above us (a Scaffold with a bottom bar takes
    // it out of its body), so the bar's height is the larger of the two,
    // never counting the keyboard.
    final fromView = media.viewPadding.bottom - media.viewInsets.bottom;
    return math.max(media.padding.bottom, math.max(0, fromView));
  }

  @override
  Widget build(BuildContext context) {
    // The same widgets in the same places whatever the height is. The keyboard
    // takes it to zero while somebody types, and a page that moves to another
    // place in the tree is built again from nothing: what was typed is gone,
    // the focus is gone and the keyboard closes again.
    return ColoredBox(
      color: background ?? Theme.of(context).scaffoldBackgroundColor,
      child: Padding(
        padding: EdgeInsets.only(bottom: bottomOf(context)),
        child: MediaQuery.removePadding(
          context: context,
          removeBottom: true,
          child: child,
        ),
      ),
    );
  }
}

/// A page pushed outside the tab shell (a settings page, the download
/// permission, the diagnostics) with [SystemBarInset] applied once.
class EncorePageRoute<T> extends MaterialPageRoute<T> {
  EncorePageRoute({
    required WidgetBuilder builder,
    super.settings,
    super.fullscreenDialog,
    super.maintainState,
    super.allowSnapshotting,
  }) : super(
          builder: (context) => SystemBarInset(child: builder(context)),
        );
}
