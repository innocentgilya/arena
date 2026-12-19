import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

/// Brand colours: the StudyArena website's blues on white.
const brandBlue = Color(0xFF1769E8);
const brandBlueDark = Color(0xFF0056B3);
const brandNavy = Color(0xFF04091E);
const blueWash = Color(0xFFE5F0FF);
const deepBlue = Color(0xFF101D4D); // sidebar, highlight cards
const deepBlueDark = Color(0xFF0B1640);
const periwinkle = Color(0xFF93A5FF); // accents on deep blue
const glass = Color(0x1AFFFFFF); // frosted panels on deep blue
const glassLine = Color(0x21FFFFFF);

/// The StudyArena wordmark in its logo font.
TextStyle logoStyle({double size = 20, Color color = Colors.white}) =>
    GoogleFonts.russoOne(fontSize: size, color: color);

/// Deep-blue gradient used for the sidebar and highlight cards.
const deepGradient = LinearGradient(
  begin: Alignment.topLeft,
  end: Alignment.bottomRight,
  colors: [deepBlueDark, Color(0xFF1A2B63), Color(0xFF2446A8)],
);
const brandOrange = Color(0xFFF97316); // streaks
const xpGold = Color(0xFFF5B700);
const successGreen = Color(0xFF16A34A);
const errorRed = Color(0xFFDC2626);

ThemeData buildTheme(Brightness brightness, {bool googleFonts = true}) {
  final dark = brightness == Brightness.dark;
  final scheme =
      ColorScheme.fromSeed(
        seedColor: brandBlue,
        brightness: brightness,
        secondary: brandBlueDark,
        tertiary: xpGold,
      ).copyWith(
        primary: dark ? const Color(0xFF93C5FD) : brandBlue,
        primaryContainer: dark ? null : blueWash,
        onPrimaryContainer: dark ? null : brandBlueDark,
        secondaryContainer: dark ? null : const Color(0xFFF4F8FF),
        surface: dark ? const Color(0xFF0B1220) : Colors.white,
        onSurface: dark ? null : const Color(0xFF0B1B3F),
        onSurfaceVariant: dark ? null : const Color(0xFF5B6B8C),
        outlineVariant: dark ? null : const Color(0xFFE3EBF8),
      );
  final base = ThemeData(
    colorScheme: scheme,
    useMaterial3: true,
    brightness: brightness,
  );
  // ThemeData only adds font sizes when the theme is applied, so styles copied
  // into component themes (app bar titles) would otherwise have none.
  final sized = Typography.englishLike2021.merge(base.textTheme);
  final text = googleFonts ? GoogleFonts.nunitoTextTheme(sized) : sized;
  final rounded = RoundedRectangleBorder(
    borderRadius: BorderRadius.circular(16),
  );

  return base.copyWith(
    textTheme: text.copyWith(
      headlineLarge: text.headlineLarge?.copyWith(fontWeight: FontWeight.w800),
      headlineMedium: text.headlineMedium?.copyWith(
        fontWeight: FontWeight.w800,
      ),
      headlineSmall: text.headlineSmall?.copyWith(fontWeight: FontWeight.w800),
      titleLarge: text.titleLarge?.copyWith(fontWeight: FontWeight.w800),
      titleMedium: text.titleMedium?.copyWith(fontWeight: FontWeight.w700),
      titleSmall: text.titleSmall?.copyWith(fontWeight: FontWeight.w700),
      labelLarge: text.labelLarge?.copyWith(fontWeight: FontWeight.w800),
    ),
    scaffoldBackgroundColor: scheme.surface,
    appBarTheme: AppBarTheme(
      centerTitle: false,
      backgroundColor: scheme.surface,
      scrolledUnderElevation: 0,
      titleTextStyle: text.titleLarge?.copyWith(
        fontWeight: FontWeight.w800,
        color: scheme.onSurface,
      ),
    ),
    cardTheme: CardThemeData(
      elevation: 0,
      color: dark ? const Color(0xFF111A2B) : Colors.white,
      clipBehavior: Clip.antiAlias,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(20),
        side: BorderSide(
          color: scheme.outlineVariant.withValues(alpha: dark ? 0.3 : 1),
        ),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        shape: rounded,
        minimumSize: const Size(64, 52),
        textStyle: text.titleMedium?.copyWith(fontWeight: FontWeight.w800),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        shape: rounded,
        minimumSize: const Size(64, 52),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
      filled: true,
      fillColor: dark ? const Color(0xFF17201D) : Colors.white,
    ),
    chipTheme: base.chipTheme.copyWith(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
    ),
    tooltipTheme: TooltipThemeData(
      decoration: BoxDecoration(
        color: brandNavy,
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: glassLine),
      ),
      textStyle: text.labelMedium?.copyWith(
        color: Colors.white,
        fontWeight: FontWeight.w700,
      ),
      waitDuration: const Duration(milliseconds: 150),
    ),
    dividerTheme: DividerThemeData(
      color: scheme.outlineVariant,
      space: 1,
      thickness: 1,
    ),
    navigationBarTheme: NavigationBarThemeData(
      height: 64,
      iconTheme: WidgetStateProperty.resolveWith(
        (s) => IconThemeData(
          size: 22,
          color: s.contains(WidgetState.selected)
              ? scheme.secondary
              : scheme.onSurfaceVariant,
        ),
      ),
      backgroundColor: dark ? const Color(0xFF0B1220) : Colors.white,
      indicatorColor: scheme.primaryContainer,
      labelTextStyle: WidgetStatePropertyAll(
        text.labelSmall?.copyWith(fontWeight: FontWeight.w800),
      ),
    ),
    // A soft fade-and-slide between screens on every platform.
    pageTransitionsTheme: const PageTransitionsTheme(
      builders: {
        TargetPlatform.android: FadeForwardsPageTransitionsBuilder(),
        TargetPlatform.iOS: CupertinoPageTransitionsBuilder(),
        TargetPlatform.macOS: FadeForwardsPageTransitionsBuilder(),
        TargetPlatform.windows: FadeForwardsPageTransitionsBuilder(),
        TargetPlatform.linux: FadeForwardsPageTransitionsBuilder(),
        TargetPlatform.fuchsia: FadeForwardsPageTransitionsBuilder(),
      },
    ),
    navigationRailTheme: NavigationRailThemeData(
      backgroundColor: deepBlue,
      indicatorColor: const Color(0x2993A5FF),
      indicatorShape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: const BorderSide(color: glassLine),
      ),
      minWidth: 68,
      selectedIconTheme: const IconThemeData(color: Colors.white, size: 22),
      unselectedIconTheme: const IconThemeData(
        color: Color(0x9EFFFFFF),
        size: 22,
      ),
      selectedLabelTextStyle: text.labelLarge?.copyWith(
        color: scheme.onSurface,
      ),
      unselectedLabelTextStyle: text.labelLarge?.copyWith(
        color: scheme.onSurfaceVariant,
        fontWeight: FontWeight.w600,
      ),
    ),
    dialogTheme: DialogThemeData(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24)),
    ),
  );
}

/// Width breakpoints used across the app (Material 3 window size classes).
class Breakpoints {
  static const medium = 600.0; // tablets in portrait, small browser windows
  static const expanded = 840.0; // tablets in landscape, desktop browsers
}
