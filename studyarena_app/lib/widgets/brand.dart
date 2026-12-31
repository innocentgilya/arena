import 'package:flutter/material.dart';

import '../core/theme.dart';

/// The StudyArena fan (the crowned crane's feathers), as on the website. If the logo
/// changes, change these numbers and the same ones in tool/make_icons.py.
const fanColours = [
  Color(0xFF1769E8),
  Color(0xFF1F86EE),
  Color(0xFF22A3E0),
  Color(0xFF2BBCC0),
  Color(0xFF55C98F),
  Color(0xFF8ED468),
  Color(0xFFB5DA52),
  Color(0xFFD2DD47),
];
const _angles = [-172, -149, -125, -101.5, -78.5, -55, -31, -8];
const fanRatio = 184 / 116;

/// The fan, `width` wide. [lit] is how far each feather has opened, from 0 to 1.
class Fan extends StatelessWidget {
  const Fan({super.key, this.width = 40, this.onNavy = true, this.lit});

  final double width;
  final bool onNavy;
  final List<double>? lit;

  @override
  Widget build(BuildContext context) => CustomPaint(
    size: Size(width, width / fanRatio),
    painter: FanPainter(lit ?? List.filled(8, 1), onNavy: onNavy),
  );
}

class FanPainter extends CustomPainter {
  const FanPainter(this.lit, {this.onNavy = true});

  final List<double> lit;
  final bool onNavy;

  static final _feather = Path()
    ..moveTo(26, 0)
    ..cubicTo(46, -13, 72, -18, 88, 0)
    ..cubicTo(72, 18, 46, 13, 26, 0)
    ..close();
  static final _head = Path()
    ..moveTo(-22, 6)
    ..arcToPoint(const Offset(22, 6), radius: const Radius.circular(22))
    ..close();

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()..isAntiAlias = true;
    canvas
      ..save()
      ..scale(size.width / 184)
      ..translate(92, 98); // the middle of the head
    for (var i = 0; i < 8; i++) {
      canvas
        ..save()
        ..rotate(_angles[i] * 3.141592653589793 / 180);
      if (lit[i] < 1) {
        paint.color = onNavy ? const Color(0xFF2B3A72) : lineBlue;
        canvas.drawPath(_feather, paint);
      }
      if (lit[i] > 0) {
        // the colour grows out from the head
        canvas
          ..translate(26, 0)
          ..scale(lit[i])
          ..translate(-26, 0);
        canvas.drawPath(_feather, paint..color = fanColours[i]);
      }
      canvas.restore();
    }
    canvas
      ..drawPath(_head, paint..color = onNavy ? Colors.white : brandNavy)
      ..restore();
  }

  @override
  bool shouldRepaint(FanPainter old) => old.lit != lit || old.onNavy != onNavy;
}

/// The name on its own: STUDY in white, ARENA in lime, for navy backgrounds.
class Wordmark extends StatelessWidget {
  const Wordmark({super.key, this.size = 26});

  final double size;

  @override
  Widget build(BuildContext context) => Text.rich(
    const TextSpan(
      text: 'STUDY',
      children: [
        TextSpan(
          text: 'ARENA',
          style: TextStyle(color: brandLime),
        ),
      ],
    ),
    semanticsLabel: 'StudyArena',
    style: displayStyle(size, color: Colors.white),
  );
}

/// The fan with the name beside it.
class Logo extends StatelessWidget {
  const Logo({super.key, this.size = 26});

  final double size;

  @override
  Widget build(BuildContext context) => Row(
    mainAxisSize: MainAxisSize.min,
    children: [
      Fan(width: size * 1.7),
      SizedBox(width: size * .4),
      Wordmark(size: size),
    ],
  );
}

/// A big slanted heading in capitals, like the website's.
/// Words in [square brackets] sit on a lime block; words in {curly ones} turn lime.
class Headline extends StatelessWidget {
  const Headline(
    this.text, {
    super.key,
    this.size = 44,
    this.color = brandNavy,
  });

  final String text;
  final double size;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final style = displayStyle(size, color: color, height: 1);
    final plain = text.replaceAll(RegExp(r'[\[\]{}]'), '');
    final spans = <InlineSpan>[];
    text.toUpperCase().splitMapJoin(
      RegExp(r'\[(.+?)\]|\{(.+?)\}'),
      onMatch: (m) {
        if (m[1] != null) {
          spans.add(
            WidgetSpan(
              alignment: PlaceholderAlignment.middle,
              child: Container(
                color: brandLime,
                padding: EdgeInsets.fromLTRB(
                  size * .12,
                  0,
                  size * .2,
                  size * .03,
                ),
                // already scaled by the heading around it
                child: Text(
                  m[1]!,
                  textScaler: TextScaler.noScaling,
                  style: style.copyWith(color: brandNavy),
                ),
              ),
            ),
          );
        } else {
          spans.add(
            TextSpan(
              text: m[2],
              style: const TextStyle(color: brandLime),
            ),
          );
        }
        return '';
      },
      onNonMatch: (s) {
        if (s.isNotEmpty) spans.add(TextSpan(text: s));
        return '';
      },
    );
    return Semantics(
      header: true,
      label: plain,
      excludeSemantics: true,
      child: Text.rich(TextSpan(children: spans), style: style),
    );
  }
}

/// The name of a screen in the navy bar at the top.
class ScreenTitle extends StatelessWidget {
  const ScreenTitle(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) =>
      Text(text.toUpperCase(), semanticsLabel: text);
}
