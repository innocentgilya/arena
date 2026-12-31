import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

/// The website's colours (see :root in web/static/web/app.css).
const brandNavy = Color(0xFF101D4D); // bars, headings, dark sections
const midnight = Color(0xFF070F2B);
const brandBlue = Color(0xFF1769E8); // links, progress
const brandBlueDark = Color(0xFF1258C8);
const brandLime = Color(0xFFD2DD47); // buttons, highlights; never text on white
const blueWash = Color(0xFFEEF4FF);
const lineBlue = Color(0xFFD5E0F5);
const onNavy = Color(0xFFDBE5FF); // quiet text on navy
const muted = Color(0xFF46527A);
const deepBlue = brandNavy;
const glass = Color(0x1AFFFFFF); // frosted panels on navy
const glassLine = Color(0x21FFFFFF);

/// Slanted capitals for headings, as on the website.
TextStyle displayStyle(double size, {Color? color, double height = 1.1}) =>
    TextStyle(
      fontFamily: 'Barlow Condensed',
      fontWeight: FontWeight.w800,
      fontStyle: FontStyle.italic,
      fontSize: size,
      height: height,
      letterSpacing: 0,
      color: color,
    );

/// Navy for highlight cards.
const deepGradient = LinearGradient(
  begin: Alignment.topLeft,
  end: Alignment.bottomRight,
  colors: [brandNavy, Color(0xFF22316A)],
);
const brandOrange = Color(0xFFF97316); // streaks
const xpGold = Color(0xFFF5B700);
const successGreen = Color(0xFF12833F);
const errorRed = Color(0xFFC22F2F);

ThemeData buildTheme() {
  final scheme = ColorScheme.fromSeed(seedColor: brandBlue).copyWith(
    primary: brandBlue,
    primaryContainer: blueWash,
    onPrimaryContainer: brandNavy,
    secondary: brandBlueDark,
    secondaryContainer: blueWash,
    onSecondaryContainer: brandNavy,
    tertiary: xpGold,
    surface: Colors.white,
    onSurface: brandNavy,
    onSurfaceVariant: muted,
    outlineVariant: lineBlue,
    error: errorRed,
  );
  final base = ThemeData(
    colorScheme: scheme,
    useMaterial3: true,
    fontFamily: 'Nunito',
  );
  // ThemeData only adds font sizes when the theme is applied, so styles copied
  // into component themes (app bar titles) would otherwise have none.
  final text = Typography.englishLike2021.merge(base.textTheme);
  final rounded = RoundedRectangleBorder(
    borderRadius: BorderRadius.circular(8),
  );
  TextStyle? weigh(TextStyle? s, FontWeight w) => s?.copyWith(fontWeight: w);
  OutlineInputBorder field(Color c, [double w = 1]) => OutlineInputBorder(
    borderRadius: BorderRadius.circular(8),
    borderSide: BorderSide(color: c, width: w),
  );

  return base.copyWith(
    textTheme: text.copyWith(
      headlineLarge: displayStyle(38, color: brandNavy),
      headlineMedium: displayStyle(33, color: brandNavy),
      headlineSmall: displayStyle(29, color: brandNavy),
      titleLarge: weigh(text.titleLarge, FontWeight.w800),
      titleMedium: weigh(text.titleMedium, FontWeight.w800),
      titleSmall: weigh(text.titleSmall, FontWeight.w700),
      labelLarge: weigh(text.labelLarge, FontWeight.w800),
    ),
    scaffoldBackgroundColor: Colors.white,
    appBarTheme: AppBarTheme(
      centerTitle: false,
      backgroundColor: brandNavy,
      foregroundColor: Colors.white,
      surfaceTintColor: Colors.transparent,
      scrolledUnderElevation: 0,
      systemOverlayStyle: SystemUiOverlayStyle.light,
      titleTextStyle: displayStyle(26, color: Colors.white),
    ),
    bottomSheetTheme: const BottomSheetThemeData(
      backgroundColor: Colors.white,
      surfaceTintColor: Colors.transparent,
    ),
    cardTheme: CardThemeData(
      elevation: 0,
      color: Colors.white,
      clipBehavior: Clip.antiAlias,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: const BorderSide(color: lineBlue),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: brandLime,
        foregroundColor: brandNavy,
        shape: rounded,
        minimumSize: const Size(64, 52),
        textStyle: weigh(text.titleMedium, FontWeight.w800),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: brandNavy,
        side: const BorderSide(color: Color(0xFF8B9AC2)),
        shape: rounded,
        minimumSize: const Size(64, 52),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      border: field(const Color(0xFF8B9AC2)),
      enabledBorder: field(const Color(0xFF8B9AC2)),
      focusedBorder: field(brandBlue, 2),
      filled: true,
      fillColor: Colors.white,
    ),
    segmentedButtonTheme: SegmentedButtonThemeData(
      style: ButtonStyle(
        shape: WidgetStatePropertyAll(rounded),
        side: const WidgetStatePropertyAll(BorderSide(color: lineBlue)),
        foregroundColor: const WidgetStatePropertyAll(brandNavy),
        backgroundColor: WidgetStateProperty.resolveWith(
          (s) => s.contains(WidgetState.selected) ? brandLime : Colors.white,
        ),
      ),
    ),
    chipTheme: base.chipTheme.copyWith(
      backgroundColor: Colors.white,
      selectedColor: brandLime,
      checkmarkColor: brandNavy,
      side: const BorderSide(color: lineBlue),
      labelStyle: text.labelLarge?.copyWith(
        color: brandNavy,
        fontWeight: FontWeight.w700,
      ),
      shape: rounded,
    ),
    tooltipTheme: TooltipThemeData(
      decoration: BoxDecoration(
        color: brandNavy,
        borderRadius: BorderRadius.circular(8),
      ),
      textStyle: text.labelMedium?.copyWith(
        color: Colors.white,
        fontWeight: FontWeight.w700,
      ),
      waitDuration: const Duration(milliseconds: 150),
    ),
    dividerTheme: const DividerThemeData(
      color: lineBlue,
      space: 1,
      thickness: 1,
    ),
    navigationBarTheme: NavigationBarThemeData(
      height: 66,
      backgroundColor: brandNavy,
      surfaceTintColor: Colors.transparent,
      indicatorColor: brandLime,
      indicatorShape: rounded,
      iconTheme: WidgetStateProperty.resolveWith(
        (s) => IconThemeData(
          size: 22,
          color: s.contains(WidgetState.selected) ? brandNavy : onNavy,
        ),
      ),
      labelTextStyle: WidgetStateProperty.resolveWith(
        (s) => text.labelMedium?.copyWith(
          fontWeight: FontWeight.w800,
          letterSpacing: 0,
          color: s.contains(WidgetState.selected) ? brandLime : onNavy,
        ),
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
      backgroundColor: brandNavy,
      indicatorColor: brandLime,
      indicatorShape: rounded,
      minWidth: 92,
      selectedIconTheme: const IconThemeData(color: brandNavy, size: 24),
      unselectedIconTheme: const IconThemeData(color: onNavy, size: 24),
      selectedLabelTextStyle: text.labelLarge?.copyWith(
        color: brandLime,
        letterSpacing: 0,
        fontWeight: FontWeight.w800,
      ),
      unselectedLabelTextStyle: text.labelLarge?.copyWith(
        color: onNavy,
        letterSpacing: 0,
        fontWeight: FontWeight.w700,
      ),
    ),
    dialogTheme: DialogThemeData(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
    ),
  );
}

/// Width breakpoints used across the app (Material 3 window size classes).
class Breakpoints {
  static const medium = 600.0; // tablets in portrait, small browser windows
  static const expanded = 840.0; // tablets in landscape, desktop browsers
}
