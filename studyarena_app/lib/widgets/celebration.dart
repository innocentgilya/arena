import 'dart:math' as math;

import 'package:audioplayers/audioplayers.dart';
import 'package:flutter/material.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../core/learning_models.dart';
import '../core/theme.dart';

/// Short sound effects: correct, wrong, levelup, celebrate, trophy.
class Sounds {
  Sounds._();

  static final _players = <String, AudioPlayer>{};
  static bool _on = true;
  static bool _loaded = false;

  static bool get on => _on;

  /// Load sounds ahead of time so they play the moment they are needed.
  static Future<void> warmUp(List<String> names) async {
    for (final name in names) {
      try {
        final player = _players.putIfAbsent(name, () {
          final p = AudioPlayer();
          p.setReleaseMode(ReleaseMode.stop);
          return p;
        });
        await player.setSource(AssetSource('sounds/$name.wav'));
      } catch (_) {}
    }
  }

  static Future<void> load() async {
    if (_loaded) return;
    _loaded = true;
    try {
      _on =
          (await SharedPreferences.getInstance()).getBool('sounds_on') ?? true;
    } catch (_) {}
  }

  static Future<void> setOn(bool value) async {
    _on = value;
    try {
      await (await SharedPreferences.getInstance()).setBool('sounds_on', value);
    } catch (_) {}
  }

  static Future<void> play(String name) async {
    await load();
    if (!_on) return;
    try {
      final player = _players.putIfAbsent(name, () {
        final p = AudioPlayer();
        p.setReleaseMode(ReleaseMode.stop);
        return p;
      });
      await player.stop();
      // If the sound cannot start promptly (slow first load, or a browser that
      // blocks it), skip it rather than letting it play late.
      await player
          .play(AssetSource('sounds/$name.wav'), volume: 0.7)
          .timeout(
            const Duration(milliseconds: 1200),
            onTimeout: () => player.stop(),
          );
    } catch (_) {
      // Sound is a bonus: never let it break the app.
    }
  }
}

/// Phosphor icon names sent by the server, as filled icons.
IconData celebrationIcon(String name) => switch (name) {
  'footprints' => PhosphorIconsFill.footprints,
  'target' => PhosphorIconsFill.target,
  'gear-six' => PhosphorIconsFill.gearSix,
  'rocket-launch' => PhosphorIconsFill.rocketLaunch,
  'crosshair' => PhosphorIconsFill.crosshair,
  'lightning' => PhosphorIconsFill.lightning,
  'check-circle' => PhosphorIconsFill.checkCircle,
  'calendar-check' => PhosphorIconsFill.calendarCheck,
  'flame' => PhosphorIconsFill.flame,
  'fire' => PhosphorIconsFill.fire,
  'crown' => PhosphorIconsFill.crown,
  'path' => PhosphorIconsFill.path,
  'mountains' => PhosphorIconsFill.mountains,
  'graduation-cap' => PhosphorIconsFill.graduationCap,
  'exam' => PhosphorIconsFill.exam,
  'files' => PhosphorIconsFill.files,
  'timer' => PhosphorIconsFill.timer,
  'seal-check' => PhosphorIconsFill.sealCheck,
  'sword' => PhosphorIconsFill.sword,
  'shield-star' => PhosphorIconsFill.shieldStar,
  'ranking' => PhosphorIconsFill.ranking,
  'medal' => PhosphorIconsFill.medal,
  'trophy' => PhosphorIconsFill.trophy,
  'diamond' => PhosphorIconsFill.diamond,
  'calendar-star' => PhosphorIconsFill.calendarStar,
  'calendar-dots' => PhosphorIconsFill.calendarDots,
  'crown-simple' => PhosphorIconsFill.crownSimple,
  'flag-banner' => PhosphorIconsFill.flagBanner,
  'arrow-fat-lines-up' => PhosphorIconsFill.arrowFatLinesUp,
  'medal-military' => PhosphorIconsFill.medalMilitary,
  'users-three' => PhosphorIconsFill.usersThree,
  _ => PhosphorIconsFill.star,
};

const _soundFor = {
  'trophy': 'trophy',
  'mastery': 'levelup',
  'level': 'levelup',
};

Color _colourFor(Celebration c) {
  if (c.color != null) return Color(c.color!);
  return switch (c.kind) {
    'level' => const Color(0xFFE0A100),
    'streak' => brandOrange,
    'goal' => successGreen,
    _ => brandBlue,
  };
}

/// Shows each celebration in turn: confetti, a sound, and a card to dismiss.
Future<void> showCelebrations(
  BuildContext context,
  List<Celebration> items,
) async {
  for (var i = 0; i < items.length; i++) {
    if (!context.mounted) return;
    final c = items[i];
    Sounds.play(_soundFor[c.kind] ?? 'celebrate');
    await showGeneralDialog<void>(
      context: context,
      barrierDismissible: true,
      barrierLabel: 'Close',
      barrierColor: const Color(0x8C070F2B),
      transitionDuration: const Duration(milliseconds: 450),
      pageBuilder: (context, _, __) => _CelebrationCard(
        celebration: c,
        last: i == items.length - 1,
        position: items.length > 1 ? '${i + 1} of ${items.length}' : null,
      ),
      transitionBuilder: (context, anim, _, child) => ScaleTransition(
        scale: CurvedAnimation(parent: anim, curve: Curves.elasticOut),
        child: FadeTransition(opacity: anim, child: child),
      ),
    );
  }
}

class _CelebrationCard extends StatelessWidget {
  const _CelebrationCard({
    required this.celebration,
    required this.last,
    this.position,
  });

  final Celebration celebration;
  final bool last;
  final String? position;

  @override
  Widget build(BuildContext context) {
    final colour = _colourFor(celebration);
    final diamond = celebration.tier == 'diamond';
    final text = Theme.of(context).textTheme;
    return Stack(
      children: [
        const Positioned.fill(child: IgnorePointer(child: Confetti())),
        Center(
          child: Material(
            color: Colors.transparent,
            child: Container(
              width: 380,
              margin: const EdgeInsets.all(24),
              padding: const EdgeInsets.fromLTRB(26, 32, 26, 22),
              decoration: BoxDecoration(
                gradient: const LinearGradient(
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                  colors: [deepBlue, Color(0xFF070F2B)],
                ),
                borderRadius: BorderRadius.circular(24),
                border: Border.all(color: glassLine),
                boxShadow: const [
                  BoxShadow(
                    color: Color(0x66070F2B),
                    blurRadius: 60,
                    offset: Offset(0, 24),
                  ),
                ],
              ),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  TweenAnimationBuilder<double>(
                    tween: Tween(begin: 0, end: 1),
                    duration: const Duration(milliseconds: 900),
                    curve: Curves.elasticOut,
                    builder: (_, v, child) => Transform.rotate(
                      angle: (1 - v) * -3,
                      child: Transform.scale(scale: v, child: child),
                    ),
                    child: Container(
                      width: 100,
                      height: 100,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        color: diamond ? null : colour,
                        gradient: diamond
                            ? const LinearGradient(
                                colors: [
                                  Color(0xFF60A5FA),
                                  Color(0xFF6366F1),
                                  Color(0xFF22D3EE),
                                ],
                              )
                            : null,
                        boxShadow: [
                          BoxShadow(
                            color: colour.withValues(alpha: 0.6),
                            blurRadius: 36,
                          ),
                        ],
                        border: Border.all(color: Colors.white24, width: 5),
                      ),
                      child: Icon(
                        celebrationIcon(celebration.icon),
                        color: Colors.white,
                        size: 48,
                      ),
                    ),
                  ),
                  const SizedBox(height: 18),
                  Text(
                    celebration.title,
                    textAlign: TextAlign.center,
                    style: text.titleLarge?.copyWith(
                      color: Colors.white,
                      fontWeight: FontWeight.w900,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    celebration.message,
                    textAlign: TextAlign.center,
                    style: text.bodyMedium?.copyWith(color: Colors.white70),
                  ),
                  const SizedBox(height: 22),
                  SizedBox(
                    width: double.infinity,
                    child: FilledButton(
                      style: FilledButton.styleFrom(
                        backgroundColor: Colors.white,
                        foregroundColor: brandBlueDark,
                        minimumSize: const Size.fromHeight(48),
                      ),
                      onPressed: () => Navigator.of(context).pop(),
                      child: Text(last ? 'Awesome!' : 'Next'),
                    ),
                  ),
                  if (position != null) ...[
                    const SizedBox(height: 10),
                    Text(
                      position!,
                      style: text.bodySmall?.copyWith(color: Colors.white54),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ),
      ],
    );
  }
}

/// A burst of confetti from both sides of the screen.
class Confetti extends StatefulWidget {
  const Confetti({super.key, this.count = 160});

  final int count;

  @override
  State<Confetti> createState() => _ConfettiState();
}

class _ConfettiState extends State<Confetti>
    with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 3200),
  )..forward();
  final _rand = math.Random();
  late final List<_Bit> _bits = List.generate(widget.count, (i) {
    final left = i.isEven;
    return _Bit(
      left: left,
      y: 0.55 + _rand.nextDouble() * 0.3,
      vx: 6 + _rand.nextDouble() * 9,
      vy: -(10 + _rand.nextDouble() * 12),
      size: 4 + _rand.nextDouble() * 5,
      spin: _rand.nextDouble() * 6,
      spinSpeed: (_rand.nextDouble() - .5) * .3,
      colour: _colours[i % _colours.length],
      shape: i % 3,
    );
  });

  static const _colours = [
    Color(0xFF1769E8),
    Color(0xFF3B82F6),
    Color(0xFF93A5FF),
    Color(0xFFFFD45C),
    Color(0xFFFF9A4D),
    Color(0xFF22C55E),
    Colors.white,
    Color(0xFF0EA5E9),
  ];

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (MediaQuery.of(context).disableAnimations) {
      return const SizedBox.shrink();
    }
    return AnimatedBuilder(
      animation: _c,
      builder: (_, __) =>
          CustomPaint(painter: _ConfettiPainter(_bits, _c.value * 3200 / 16.7)),
    );
  }
}

class _Bit {
  _Bit({
    required this.left,
    required this.y,
    required this.vx,
    required this.vy,
    required this.size,
    required this.spin,
    required this.spinSpeed,
    required this.colour,
    required this.shape,
  });

  final bool left;
  final double y, vx, vy, size, spin, spinSpeed;
  final Color colour;
  final int shape;
}

class _ConfettiPainter extends CustomPainter {
  _ConfettiPainter(this.bits, this.frames);

  final List<_Bit> bits;
  final double frames; // ~60 per second

  @override
  void paint(Canvas canvas, Size size) {
    final fade = (1 - frames / 191).clamp(0.0, 1.0);
    if (fade <= 0) return;
    final paint = Paint();
    for (final b in bits) {
      // closed form of: vy += 0.32; vx *= 0.99 each frame
      final drag = (1 - math.pow(0.99, frames)) / 0.01;
      final dx = b.vx * drag;
      final dy = b.vy * frames + 0.16 * frames * frames;
      final x = b.left ? -10 + dx : size.width + 10 - dx;
      final y = size.height * b.y + dy;
      paint.color = b.colour.withValues(alpha: fade);
      canvas.save();
      canvas.translate(x, y);
      canvas.rotate(b.spin + b.spinSpeed * frames);
      switch (b.shape) {
        case 0:
          canvas.drawRect(
            Rect.fromCenter(
              center: Offset.zero,
              width: b.size * 2,
              height: b.size,
            ),
            paint,
          );
        case 1:
          canvas.drawCircle(Offset.zero, b.size / 1.6, paint);
        default:
          canvas.drawPath(
            Path()
              ..moveTo(0, -b.size)
              ..lineTo(b.size, b.size)
              ..lineTo(-b.size, b.size)
              ..close(),
            paint,
          );
      }
      canvas.restore();
    }
  }

  @override
  bool shouldRepaint(_ConfettiPainter old) => old.frames != frames;
}
