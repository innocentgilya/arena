import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Small key/value store for tokens and preferences.
///
/// Phones and tablets use the OS keychain/keystore. Browsers use local
/// storage: secure storage on the web needs HTTPS, and the app is often
/// opened over plain http on the local network while testing.
class KeyStore {
  const KeyStore();

  static const _secure = FlutterSecureStorage();

  Future<String?> read(String key) async => kIsWeb
      ? (await SharedPreferences.getInstance()).getString(key)
      : _secure.read(key: key);

  Future<void> write(String key, String? value) async {
    if (value == null) return delete(key);
    if (kIsWeb) {
      await (await SharedPreferences.getInstance()).setString(key, value);
    } else {
      await _secure.write(key: key, value: value);
    }
  }

  Future<void> delete(String key) async {
    if (kIsWeb) {
      await (await SharedPreferences.getInstance()).remove(key);
    } else {
      await _secure.delete(key: key);
    }
  }
}
