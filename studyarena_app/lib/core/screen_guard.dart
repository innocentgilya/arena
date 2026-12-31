import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

/// Blocks screenshots and screen recording while a book is open.
///
/// Android refuses them. iPhones and iPads give a blank picture, and the page is
/// covered in the app switcher. Nothing can stop a photo taken with another phone,
/// which is why every page also carries the reader's email.
class ScreenGuard {
  // The screen_protector plugin. Called directly because its own Dart methods
  // don't say whether the phone really did it.
  static const _channel = MethodChannel('screen_protector');

  static bool get _iOS => defaultTargetPlatform == TargetPlatform.iOS;

  static bool get _phone =>
      !kIsWeb && (_iOS || defaultTargetPlatform == TargetPlatform.android);

  /// Throws if the phone can't do it, so the book stays closed.
  static Future<void> on() async {
    if (!_phone) return;
    await _must('preventScreenshotOn');
    if (_iOS) {
      await _must('preventScreenRecordOn');
      await _must('protectDataLeakageWithColor', {'hexColor': '#101D4D'});
    }
  }

  static Future<void> off() async {
    if (!_phone) return;
    await _channel.invokeMethod<bool>('preventScreenshotOff');
    if (_iOS) {
      await _channel.invokeMethod<bool>('preventScreenRecordOff');
      await _channel.invokeMethod<bool>('protectDataLeakageWithColorOff');
    }
  }

  static Future<void> _must(String method, [Map<String, String>? args]) async {
    if (await _channel.invokeMethod<bool>(method, args) != true) {
      throw StateError('Screenshots could not be blocked.');
    }
  }
}
