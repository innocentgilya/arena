import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/brand.dart';

/// The start-up screen: the feathers light up one by one, then the name comes in.
/// It begins exactly like the picture the phone shows while the app is opening.
class SplashScreen extends StatefulWidget {
  const SplashScreen({super.key});

  @override
  State<SplashScreen> createState() => _SplashScreenState();
}

class _SplashScreenState extends State<SplashScreen>
    with SingleTickerProviderStateMixin {
  late final _c = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 2100),
  );
  bool _started = false;
  bool _done = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_started) return;
    _started = true;
    if (MediaQuery.disableAnimationsOf(context)) {
      _c.value = 1;
      Future.delayed(const Duration(milliseconds: 600), _finish);
    } else {
      _c.forward().whenComplete(_finish);
    }
  }

  void _finish() {
    if (!mounted) return;
    setState(() => _done = true);
    context.read<Session>().finishIntro();
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  double _part(double from, double to, Curve curve) =>
      curve.transform(((_c.value - from) / (to - from)).clamp(0, 1));

  @override
  Widget build(BuildContext context) {
    final tablet =
        MediaQuery.sizeOf(context).shortestSide >= Breakpoints.medium;
    return Scaffold(
      backgroundColor: brandNavy,
      body: AnimatedBuilder(
        animation: _c,
        builder: (context, _) {
          final grow = 1 + (tablet ? .5 : .15) * _part(0, .6, Curves.easeInOut);
          final width = 160 * grow;
          final name = _part(.48, .72, Curves.easeOutCubic);
          final line = _part(.62, .85, Curves.easeOut);
          // The fan starts in the exact middle, where the phone drew it, then moves up
          // as the name comes in, so the fan and the name end up centred together.
          final up = (tablet ? 62.0 : 52.0) * name;
          return Transform.translate(
            offset: Offset(0, -up),
            child: Stack(
              fit: StackFit.expand,
              children: [
                Center(
                  child: Fan(
                    key: const Key('splash-fan'),
                    width: width,
                    lit: [
                      for (var i = 0; i < 8; i++)
                        _part(.04 + i * .05, .24 + i * .05, Curves.easeOutBack),
                    ],
                  ),
                ),
                // The name hangs just below the fan.
                Align(
                  alignment: Alignment.topCenter,
                  child: Padding(
                    padding: EdgeInsets.only(
                      top:
                          MediaQuery.sizeOf(context).height / 2 +
                          width / fanRatio / 2 +
                          24,
                    ),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Opacity(
                          opacity: name,
                          child: Transform.translate(
                            offset: Offset(0, 18 * (1 - name)),
                            child: Wordmark(size: tablet ? 60 : 46),
                          ),
                        ),
                        const SizedBox(height: 6),
                        Opacity(
                          opacity: line,
                          child: Text(
                            'Practice makes perfect',
                            style: TextStyle(
                              color: onNavy,
                              fontSize: tablet ? 20 : 16,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ),
                        const SizedBox(height: 28),
                        // Only when the internet is slower than the animation.
                        SizedBox(
                          width: 120,
                          height: 4,
                          child: _done
                              ? const LinearProgressIndicator(
                                  color: brandLime,
                                  backgroundColor: Color(0xFF2B3A72),
                                )
                              : null,
                        ),
                      ],
                    ),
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
