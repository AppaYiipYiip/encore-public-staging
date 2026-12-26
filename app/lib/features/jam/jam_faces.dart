/// Who is listening, on the Jam page (P4-26): the song's cover in the middle, everybody's faces around it, and behind them each person's
/// colour flowing through the others like two liquids. It moves while it can be seen and the music plays, is still with "Remove
/// animations" or the battery saver, and the faces can be pushed off the screen.
library;

import 'dart:async';
import 'dart:math' as math;
import 'dart:ui' as ui;

import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter/scheduler.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../app/power_wiring.dart';
import '../../core/logger.dart';
import '../../data/db/app_database.dart';
import '../../data/jam/jam_models.dart';
import '../../design/tokens.dart';
import '../../playback/queue_model.dart';
import '../common/cover_art.dart';
import 'jam_faces_hidden.dart';
import 'jam_faces_model.dart';
import 'jam_song_row.dart';

final jamColourBookProvider = Provider<JamColourBook>((ref) => JamColourBook());

final _coverRowProvider = FutureProvider.autoDispose
    .family<TrackRow?, String>((ref, entry) => jamSongRow(ref.read, entry));

/// The picture in the middle of the stage.
final jamCoverBuilderProvider = Provider<Widget Function(JamEntry?)>(
    (ref) => (entry) => _Cover(entry: entry));

class _Cover extends ConsumerWidget {
  const _Cover({required this.entry});

  final JamEntry? entry;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.colors;
    final song = entry;
    if (song == null) {
      return ColoredBox(
        color: c.surfaceHigh,
        child: Icon(Icons.library_music_outlined, size: 48, color: c.onBgMuted),
      );
    }
    final row = ref.watch(_coverRowProvider(song.ref)).value;
    final item = row == null ? null : QueueItem.fromTrack(row, uid: 0);
    return CoverArt(
      coverArtId: item?.coverArt,
      imageUrl: item?.imageUrl,
      radius: 0,
      fallbackArtist: song.song.album == null ? null : song.song.artist,
      fallbackLabel: song.song.album ?? song.song.title,
    );
  }
}

class JamStage extends ConsumerStatefulWidget {
  const JamStage(
      {super.key,
      required this.jam,
      required this.me,
      this.room = double.infinity});

  final JamSnapshot jam;
  final JamIdent? me;

  /// The height of the page it is at the top of: it takes no more than that, so that nobody is under the fold.
  final double room;

  @override
  ConsumerState<JamStage> createState() => JamStageState();
}

@visibleForTesting
class JamStageState extends ConsumerState<JamStage>
    with SingleTickerProviderStateMixin, AutomaticKeepAliveClientMixin {
  final model = JamStageModel();
  final smoothness = JamSmoothness();
  late final Ticker _ticker;
  Duration _last = Duration.zero;
  ScrollPosition? _scroll;
  bool _scrolledAway = false;

  /// Still with "Remove animations" and with the battery saver (docs/16 section 4). The phone is asked about the saver when the page
  /// opens, when the app comes back and now and then: the saver can switch itself on.
  bool _animationsOff = false;
  bool _saver = false;
  static const Duration _askEvery = Duration(seconds: 30);
  Timer? _asking;
  late final AppLifecycleListener _lifecycle;

  String? _jamId;
  Set<JamIdent> _people = const {};
  Map<JamIdent, String> _names = const {};
  String? _said;
  Color? _saidColour;
  Timer? _unsay;

  /// Whether frames are being asked for.
  bool get ticking => _ticker.isActive && !_ticker.muted;

  @override
  bool get wantKeepAlive => true;

  @override
  void initState() {
    super.initState();
    _ticker = createTicker(_tick);
    SchedulerBinding.instance.addTimingsCallback(_timings);
    _lifecycle = AppLifecycleListener(onResume: () => unawaited(_askPower()));
    _asking = Timer.periodic(_askEvery, (_) {
      // Muted: the page is covered or another tab is shown.
      if (!_ticker.muted) unawaited(_askPower());
    });
    unawaited(_askPower());
  }

  Future<void> _askPower() async {
    final reading = await ref.read(powerProbeProvider).read();
    final saver = reading?.powerSave ?? false;
    if (!mounted || saver == _saver) return;
    setState(() {
      _saver = saver;
      model.still = _animationsOff || saver;
      _read();
    });
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _animationsOff = MediaQuery.disableAnimationsOf(context);
    model.still = _animationsOff || _saver;
    final scroll = Scrollable.maybeOf(context)?.position;
    if (scroll != _scroll) {
      _scroll?.removeListener(_scrolled);
      _scroll = scroll?..addListener(_scrolled);
    }
    _read();
  }

  @override
  void didUpdateWidget(JamStage oldWidget) {
    super.didUpdateWidget(oldWidget);
    _read();
  }

  @override
  void dispose() {
    SchedulerBinding.instance.removeTimingsCallback(_timings);
    _scroll?.removeListener(_scrolled);
    _unsay?.cancel();
    _asking?.cancel();
    _lifecycle.dispose();
    _ticker.dispose();
    model.dispose();
    super.dispose();
  }

  void _tick(Duration elapsed) {
    // A gap (the page was covered, a slow frame) is not jumped over.
    final dt = math.min((elapsed - _last).inMicroseconds / 1e6, 0.1);
    _last = elapsed;
    final drawn = model.bodies.length;
    final moving = model.step(dt);
    // Somebody is gone for good: their face leaves the tree too.
    if (model.bodies.length != drawn) setState(() {});
    if (!moving) _ticker.stop();
  }

  /// Ticks while something moves and somebody can see it.
  void _wake() {
    if (model.still || _scrolledAway) {
      if (_ticker.isActive) _ticker.stop();
      return;
    }
    if (_ticker.isActive) return;
    // Too slow a phone: what stays is the movement a change makes.
    if (smoothness.level >= 2) model.playing = false;
    _last = Duration.zero;
    unawaited(_ticker.start().orCancel.catchError((_) {}));
  }

  void _scrolled() {
    final box = context.findRenderObject();
    final scroll = _scroll;
    if (box is! RenderBox || !box.hasSize || scroll == null) return;
    final viewport = RenderAbstractViewport.maybeOf(box);
    if (viewport == null) return;
    final top = viewport.getOffsetToReveal(box, 0).offset;
    final away = scroll.pixels >= top + box.size.height;
    if (away == _scrolledAway) return;
    _scrolledAway = away;
    _wake();
  }

  void _timings(List<ui.FrameTiming> frames) {
    if (!ticking) return;
    for (final f in frames) {
      if (smoothness.frame(f.buildDuration, f.rasterDuration)) {
        Log.info('jam',
            'frames are late: the Jam faces draw less (level ${smoothness.level})');
        if (smoothness.level >= 2) model.playing = false;
        if (mounted) setState(() {});
      }
    }
  }

  /// What the Jam says now, against what is on the stage.
  void _read() {
    final jam = widget.jam;
    final hidden = ref.read(jamFacesHiddenProvider) == jam.id;
    final another = jam.id != _jamId;
    if (another) {
      model.clear();
      _jamId = jam.id;
      _said = null;
      _unsay?.cancel();
    }
    final people = {for (final m in jam.members) m.person};
    final names = {for (final m in jam.members) m.person: m.name};
    final arrived = another ? const <JamIdent>{} : people.difference(_people);
    final left = another ? const <JamIdent>{} : _people.difference(people);
    final colours = ref.read(jamColourBookProvider).of(jam);
    final initials = jamInitials(jam.members);
    final shown = jamFacesShown(jam.members, widget.me);
    final ring = [
      for (final m in shown)
        (
          person: m.person,
          name: m.person == widget.me ? 'You' : m.name,
          initials: initials[m.person]!,
          colour: colours[m.person]!,
        ),
      if (jam.members.length > shown.length)
        (
          person: kJamMore,
          name: '${jam.members.length - shown.length} more',
          initials: '+${jam.members.length - shown.length}',
          colour: kJamColours.last,
        ),
    ];
    model
      ..hidden = hidden
      ..playing = jam.playing && smoothness.level < 2;
    model.show(
      ring,
      [for (final m in jam.members) colours[m.person]!],
      arrived: arrived,
      left: left,
    );
    if (!hidden) _say(arrived, left, names, colours);
    _people = people;
    _names = names;
    _wake();
  }

  void _say(Set<JamIdent> arrived, Set<JamIdent> left,
      Map<JamIdent, String> names, Map<JamIdent, Color> colours) {
    final came = [
      for (final p in arrived)
        if (p != widget.me) p
    ];
    final went = [
      for (final p in left)
        if (p != widget.me) p
    ];
    String who(List<JamIdent> ps, Map<JamIdent, String> from) {
      final first = from[ps.first] ?? 'Somebody';
      return ps.length == 1 ? first : '$first and ${ps.length - 1} more';
    }

    final words = [
      if (came.isNotEmpty) '${who(came, names)} joined',
      if (went.isNotEmpty) '${who(went, _names)} left',
    ].join(' · ');
    if (words.isEmpty) return;
    _said = words;
    _saidColour = colours[came.isNotEmpty ? came.first : went.first];
    _unsay?.cancel();
    _unsay = Timer(const Duration(seconds: 4), () {
      if (mounted) setState(() => _said = null);
    });
  }

  void _setHidden(bool hidden) {
    unawaited(ref
        .read(jamFacesHiddenProvider.notifier)
        .set(hidden ? widget.jam.id : null));
  }

  Drag? _startDrag(Offset at) => _FaceDrag(
        move: (delta) {
          model.dragBy(delta);
          _wake();
        },
        letGo: (velocity) {
          final out = model.dragEnd(velocity);
          _wake();
          if (out) _setHidden(true);
        },
      );

  @override
  Widget build(BuildContext context) {
    super.build(context);
    final c = context.colors;
    final hidden = ref.watch(jamFacesHiddenProvider) == widget.jam.id;
    ref.listen(jamFacesHiddenProvider, (_, id) {
      model.setHidden(id == widget.jam.id);
      if (model.hidden && _said != null) setState(() => _said = null);
      _wake();
    });
    final media = MediaQuery.of(context);
    final height = math.min((media.size.height * 0.42).clamp(296.0, 344.0),
        math.max(widget.room, 160.0));
    final ids = [
      ...model.ring,
      // Those on their way out are still drawn.
      for (final body in model.bodies.values)
        if (body.leaving) body.person,
    ];
    return SizedBox(
      height: height,
      child: LayoutBuilder(
        builder: (context, constraints) {
          model.stageSize = Size(constraints.maxWidth, height);
          final side = model.faceSide;
          return ClipRect(
            child: Stack(
              fit: StackFit.expand,
              children: [
                RepaintBoundary(
                  child: CustomPaint(
                    key: const ValueKey('jam-liquid'),
                    painter: _Liquid(model, level: smoothness.level),
                    willChange: ticking,
                  ),
                ),
                // Fades into the page above and below.
                IgnorePointer(
                  child: DecoratedBox(
                    decoration: BoxDecoration(
                      gradient: LinearGradient(
                        begin: Alignment.topCenter,
                        end: Alignment.bottomCenter,
                        colors: [
                          c.bg,
                          c.bg.withValues(alpha: 0),
                          c.bg.withValues(alpha: 0),
                          c.bg,
                        ],
                        stops: const [0, 0.14, 0.8, 1],
                      ),
                    ),
                  ),
                ),
                Positioned(
                  left: model.centre.dx - model.coverSide / 2,
                  top: model.centre.dy - model.coverSide / 2,
                  width: model.coverSide,
                  height: model.coverSide,
                  child: RepaintBoundary(
                    child: _CoverButton(
                      entry: widget.jam.current,
                      child: ref
                          .watch(jamCoverBuilderProvider)(widget.jam.current),
                    ),
                  ),
                ),
                IgnorePointer(
                  child: CustomPaint(painter: _Splashes(model)),
                ),
                Flow(
                  delegate: _Faces(model, ids, side: side, box: _faceBox(side)),
                  clipBehavior: Clip.none,
                  children: [
                    for (final id in ids)
                      _Face(
                        key: ValueKey(id),
                        body: model.bodies[id]!,
                        side: side,
                        hidden: hidden,
                        onDrag: _startDrag,
                      ),
                  ],
                ),
                if (_said != null)
                  Positioned(
                    top: Space.sm,
                    left: 56,
                    right: 56,
                    child: Center(
                      child: _Said(words: _said!, colour: _saidColour!),
                    ),
                  ),
                Positioned(
                  top: 0,
                  right: Space.xs,
                  child: IconButton(
                    tooltip: hidden ? 'Show faces' : 'Hide faces',
                    icon: Icon(
                      hidden
                          ? Icons.groups_rounded
                          : Icons.visibility_off_outlined,
                      size: 22,
                      color: c.onBgMuted,
                    ),
                    onPressed: () => _setHidden(!hidden),
                  ),
                ),
              ],
            ),
          );
        },
      ),
    );
  }
}

/// A face and the name under it.
Size _faceBox(double side) => Size(math.max(side, 72), side + 20);

class _FaceDrag extends Drag {
  _FaceDrag({required this.move, required this.letGo});

  final void Function(Offset delta) move;
  final void Function(Offset velocity) letGo;

  @override
  void update(DragUpdateDetails details) => move(details.delta);

  @override
  void end(DragEndDetails details) => letGo(details.velocity.pixelsPerSecond);

  @override
  void cancel() => letGo(Offset.zero);
}

class _CoverButton extends StatelessWidget {
  const _CoverButton({required this.entry, required this.child});

  final JamEntry? entry;
  final Widget child;

  @override
  Widget build(BuildContext context) => DecoratedBox(
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(Radii.hero),
          boxShadow: const [
            BoxShadow(
                color: Color(0x66000000), blurRadius: 24, offset: Offset(0, 8)),
          ],
        ),
        child: ClipRRect(
          borderRadius: BorderRadius.circular(Radii.hero),
          child: Semantics(
            button: entry != null,
            label: entry == null ? null : 'Open the player',
            child: GestureDetector(
              behavior: HitTestBehavior.opaque,
              onTap: entry == null ? null : () => context.push('/player'),
              child: ExcludeSemantics(child: child),
            ),
          ),
        ),
      );
}

class _Face extends StatelessWidget {
  const _Face({
    super.key,
    required this.body,
    required this.side,
    required this.hidden,
    required this.onDrag,
  });

  final FaceBody body;
  final double side;
  final bool hidden;
  final Drag? Function(Offset) onDrag;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final more = body.person == kJamMore;
    final circle = Container(
      width: side,
      height: side,
      alignment: Alignment.center,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        color: more ? c.surfaceHigh : body.colour,
        border: Border.all(color: c.bg, width: 3),
        boxShadow: const [
          BoxShadow(
              color: Color(0x55000000), blurRadius: 10, offset: Offset(0, 3)),
        ],
      ),
      child: Text(
        body.initials,
        textScaler: TextScaler.noScaling,
        style: context.text.titleMedium?.copyWith(
          fontSize: side * 0.36,
          fontWeight: FontWeight.w800,
          color: more ? c.onBg : const Color(0xFF14100F),
        ),
      ),
    );
    return ExcludeSemantics(
      excluding: hidden || body.leaving,
      child: Semantics(
        // One thing to stop at for each person, not one string of names.
        container: true,
        label: more ? body.name : '${body.name}, listening',
        child: ExcludeSemantics(
          child: RawGestureDetector(
            behavior: HitTestBehavior.deferToChild,
            // Takes the finger before the page's own scrolling can: a push downwards must push the face, not the page.
            gestures: {
              ImmediateMultiDragGestureRecognizer:
                  GestureRecognizerFactoryWithHandlers<
                      ImmediateMultiDragGestureRecognizer>(
                ImmediateMultiDragGestureRecognizer.new,
                (recognizer) => recognizer.onStart = onDrag,
              ),
            },
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                circle,
                SizedBox(
                  height: 20,
                  child: Center(
                    // Its own patch of the page's colour: readable over the cover and the liquid, with no blur to draw.
                    child: DecoratedBox(
                      decoration: BoxDecoration(
                        color: c.bg.withValues(alpha: 0.72),
                        borderRadius: BorderRadius.circular(Radii.pill),
                      ),
                      child: Padding(
                        padding:
                            const EdgeInsets.symmetric(horizontal: Space.sm),
                        child: Text(
                          more ? 'more' : body.name,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          textScaler: TextScaler.noScaling,
                          style: context.text.labelMedium?.copyWith(
                            color: c.onBg,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// Moves the faces without building or laying out anything.
class _Faces extends FlowDelegate {
  _Faces(this.model, this.ids, {required this.side, required this.box})
      : super(repaint: model);

  final JamStageModel model;
  final List<JamIdent> ids;
  final double side;
  final Size box;

  @override
  BoxConstraints getConstraintsForChild(int i, BoxConstraints constraints) =>
      BoxConstraints.tight(box);

  @override
  void paintChildren(FlowPaintingContext context) {
    for (var i = 0; i < context.childCount; i++) {
      final body = model.bodies[ids[i]];
      if (body == null || body.scale < 0.03) continue;
      final k = body.scale;
      context.paintChild(
        i,
        opacity: k.clamp(0.0, 1.0),
        transform: Matrix4.identity()
          ..translateByDouble(body.pos.dx, body.pos.dy, 0, 1)
          ..scaleByDouble(k, k, 1, 1)
          ..translateByDouble(-box.width / 2, -side / 2, 0, 1),
      );
    }
  }

  @override
  bool shouldRelayout(_Faces old) => old.box != box;

  @override
  bool shouldRepaint(_Faces old) => true;
}

// ------------------------------------------------------------------ the liquid

/// A soft glow and a bubble, white, drawn once and tinted for every one on the stage.
ui.Image? _sprites;
const double _cell = 128;

ui.Image _spriteSheet() {
  final recorder = ui.PictureRecorder();
  final canvas = Canvas(recorder);
  void disc(double left, List<double> alphas, List<double> stops) {
    final centre = Offset(left + _cell / 2, _cell / 2);
    canvas.drawCircle(
      centre,
      _cell / 2,
      Paint()
        ..shader = ui.Gradient.radial(
          centre,
          _cell / 2,
          [for (final a in alphas) Color.fromRGBO(255, 255, 255, a)],
          stops,
        ),
    );
  }

  disc(0, const [1, 0.72, 0.28, 0], const [0, 0.35, 0.68, 1]);
  disc(_cell, const [0.35, 0.5, 1, 0], const [0, 0.7, 0.92, 1]);
  canvas.drawCircle(
    const Offset(_cell * 1.36, _cell * 0.34),
    _cell * 0.08,
    Paint()..color = const Color(0xFFFFFFFF),
  );
  return recorder.endRecording().toImageSync(_cell.toInt() * 2, _cell.toInt());
}

/// A closed line through the middles of [points], rounded at each: no corners.
Path _round(List<Offset> points) {
  Offset middle(int i) => (points[i] + points[(i + 1) % points.length]) / 2;
  final start = middle(points.length - 1);
  final path = Path()..moveTo(start.dx, start.dy);
  for (var i = 0; i < points.length; i++) {
    final to = middle(i);
    path.quadraticBezierTo(points[i].dx, points[i].dy, to.dx, to.dy);
  }
  return path..close();
}

/// A number in [0, 1) that is always the same for the same [i] and [salt].
double _scatter(int i, int salt) => (i * 0.6180339887 + salt * 0.3819) % 1;

class _Liquid extends CustomPainter {
  _Liquid(this.model, {required this.level}) : super(repaint: model);

  final JamStageModel model;
  final int level;

  @override
  void paint(Canvas canvas, Size size) {
    final people = model.colours;
    if (people.isEmpty) return;
    // One person alone still has two shades to flow.
    final colours = people.length > 1
        ? people.take(kJamColours.length).toList()
        : [
            people.first,
            Color.lerp(people.first, const Color(0xFFFFFFFF), 0.35)!
          ];
    final sheet = _sprites ??= _spriteSheet();
    final transforms = <RSTransform>[];
    final sources = <Rect>[];
    final tints = <Color>[];
    final centre = model.centre;
    final t = model.flow;
    final k = colours.length;
    // The cover is the middle of it all; the liquid is wider than tall like the stage.
    final base = model.coverSide / 2;
    final wide = math.min(1.25, size.width / size.height);

    void sprite(Offset at, double radius, Color tint, {required bool bubble}) {
      transforms.add(RSTransform.fromComponents(
        rotation: 0,
        scale: radius * 2 / _cell,
        anchorX: _cell / 2,
        anchorY: _cell / 2,
        translateX: at.dx,
        translateY: at.dy,
      ));
      sources.add(Rect.fromLTWH(bubble ? _cell : 0, 0, _cell, _cell));
      tints.add(tint);
    }

    void atlas() {
      canvas.drawAtlas(sheet, transforms, sources, tints, BlendMode.modulate,
          null, Paint()..filterQuality = FilterQuality.low);
      transforms.clear();
      sources.clear();
      tints.clear();
    }

    // Light under it: soft spots, one of each colour after the other, turning both ways so that they pass through each other.
    final glows = level == 0 ? 16 : 8;
    for (var i = 0; i < glows; i++) {
      final way = (i ~/ k).isEven ? 1.0 : -1.0;
      final a = i * 2 * math.pi / glows + way * t * 0.22;
      final r = base * (1.35 + 0.35 * math.sin(t * 0.6 + i * 1.3));
      sprite(centre + Offset(math.cos(a) * r * wide, math.sin(a) * r), 62,
          colours[i % k].withValues(alpha: 0.3),
          bubble: false);
    }
    atlas();

    // The liquids themselves: one wavy shape for each colour, each leaning its own way round the cover, so their edges cross and
    // run into each other. Nobody has a part of the picture: who is in front changes as they turn.
    final shapes = level == 0 ? math.min(k == 2 ? 4 : k, 6) : 2;
    const points = 48;
    for (var j = 0; j < shapes; j++) {
      final way = j.isEven ? 1.0 : -1.0;
      final colour = colours[j % k];
      final lean = j * 2 * math.pi / shapes + way * t * (0.34 + 0.05 * j);
      final middle =
          centre + Offset(math.cos(lean) * 16 * wide, math.sin(lean) * 13);
      // Each a little wider than the last, so their edges lie beside each other rather than on top.
      final radius = base * (1.3 + 0.34 * j / math.max(1, shapes - 1));
      final edge = <Offset>[];
      for (var i = 0; i < points; i++) {
        final a = i * 2 * math.pi / points;
        final wave = 1 +
            0.13 * math.sin(3 * a + way * t * 1.1 + j * 2.1) +
            0.07 * math.sin(5 * a - way * t * 0.7 + j);
        edge.add(middle +
            Offset(math.cos(a) * radius * wave * wide,
                math.sin(a) * radius * wave));
      }
      final path = _round(edge);
      canvas.drawPath(
        path,
        // A band of colour along the edge, laid over the others: added up, they would end in white.
        Paint()
          ..shader = ui.Gradient.radial(middle, radius * 1.22 * wide, [
            colour.withValues(alpha: 0),
            colour.withValues(alpha: 0.24),
            colour.withValues(alpha: 0.72),
          ], const [
            0.4,
            0.68,
            1
          ]),
      );
      canvas.drawPath(
        path,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 1.5
          ..color = colour.withValues(alpha: 0.5),
      );
    }

    // Bubbles, one of each next to the other all the way round, in three lanes that turn against each other.
    const lanes = [(1.62, 18, 1.0), (1.98, 22, -1.0), (2.34, 18, 1.0)];
    const sizes = [9.0, 5.0, 12.0, 6.5];
    for (var lane = 0; lane < (level == 0 ? lanes.length : 2); lane++) {
      final (far, count, way) = lanes[lane];
      final n = level == 0 ? count : count ~/ 2;
      for (var i = 0; i < n; i++) {
        // Not evenly: bubbles that bunch and drift, not beads on a wire.
        final a = i * 2 * math.pi / n +
            way * t * (0.2 - 0.04 * lane) +
            lane +
            0.2 * math.sin(i * 2.7 + t * 0.6);
        final r = base * far +
            9 * math.sin(a * 3 + t * 1.3 + lane * 2) +
            22 * (_scatter(i, lane + 1) - 0.5);
        sprite(
          centre + Offset(math.cos(a) * r * wide, math.sin(a) * r),
          sizes[(i + lane) % 4] * (1.15 - 0.2 * lane),
          colours[(i + lane) % k].withValues(alpha: 0.95 - 0.2 * lane),
          bubble: true,
        );
      }
    }
    atlas();
  }

  @override
  bool shouldRepaint(_Liquid old) => true;
}

class _Splashes extends CustomPainter {
  _Splashes(this.model) : super(repaint: model);

  final JamStageModel model;

  @override
  void paint(Canvas canvas, Size size) {
    for (final s in model.splashes) {
      // Somebody arriving: the splash is where the face lands, a moment after it set off.
      final age = s.arriving ? s.age - 0.22 : s.age;
      if (age < 0) continue;
      final p = (age / (Splash.life - 0.22)).clamp(0.0, 1.0);
      final out = Curves.easeOutCubic.transform(p);
      final fade = 1 - p;
      canvas.drawCircle(
        s.at,
        30 + 56 * out,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 7 * fade + 1
          ..color = s.colour.withValues(alpha: fade),
      );
      final paint = Paint()..color = s.colour.withValues(alpha: fade);
      for (var i = 0; i < 12; i++) {
        final a = i * math.pi / 6 + (s.arriving ? 0.2 : 0.5);
        final far = 34 + (44 + 34 * _scatter(i, 8)) * out;
        canvas.drawCircle(
          s.at + Offset(math.cos(a), math.sin(a)) * far,
          (3 + 5 * _scatter(i, 9)) * (0.4 + 0.6 * fade),
          paint,
        );
      }
    }
  }

  @override
  bool shouldRepaint(_Splashes old) => true;
}

class _Said extends StatelessWidget {
  const _Said({required this.words, required this.colour});

  final String words;
  final Color colour;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Semantics(
      liveRegion: true,
      child: Container(
        padding: const EdgeInsets.symmetric(
            horizontal: Space.md, vertical: Space.sm),
        decoration: BoxDecoration(
          color: c.surfaceHigh,
          borderRadius: BorderRadius.circular(Radii.pill),
          border: Border.all(color: colour, width: 1.5),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 10,
              height: 10,
              decoration: BoxDecoration(shape: BoxShape.circle, color: colour),
            ),
            const SizedBox(width: Space.sm),
            Flexible(
              child: Text(words,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: context.text.labelLarge),
            ),
          ],
        ),
      ),
    );
  }
}
