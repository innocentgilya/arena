import 'dart:async';

import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'api_client.dart';
import 'key_store.dart';
import 'learning_models.dart';
import 'models.dart';
import 'studyarena_api.dart';

enum AuthStatus { starting, signedOut, signedIn }

/// Who is signed in, their profiles, and which profile is studying right now.
class Session extends ChangeNotifier {
  Session(this.api) {
    api.client.onSessionExpired = _expired;
    api.client.offline.addListener(_connectionChanged);
  }

  static const _profileKey = 'active_profile_id';
  static const _saverKey = 'data_saver';
  static const _storage = KeyStore();

  final StudyArenaApi api;

  AuthStatus status = AuthStatus.starting;

  /// Whether the start-up animation has played; the first screen waits for it.
  bool introDone = false;

  void finishIntro() {
    introDone = true;
    notifyListeners();
  }

  /// No internet right now: practice goes on, and answers wait on the phone.
  bool get offline => api.client.offline.value;

  /// Answers on this phone that the server doesn't have yet.
  int unsent = 0;

  /// Smaller book pages, and practice questions downloaded on Wi-Fi only.
  bool dataSaver = false;

  /// When the offline questions were last downloaded; null when there are none.
  DateTime? questionsSavedAt;

  /// Replaced in tests.
  Future<bool> Function() onWifi = _onWifi;

  static Future<bool> _onWifi() async {
    try {
      final now = await Connectivity().checkConnectivity();
      return now.contains(ConnectivityResult.wifi) ||
          now.contains(ConnectivityResult.ethernet);
    } catch (_) {
      return false; // can't tell, so don't spend mobile data
    }
  }

  Future<void> setDataSaver(bool on) async {
    dataSaver = on;
    notifyListeners();
    await (await SharedPreferences.getInstance()).setBool(_saverKey, on);
    if (!on) catchUp().ignore();
  }

  /// Asked for by hand, so it downloads on any connection.
  Future<void> downloadQuestions() async {
    final p = activeProfile!;
    await api.downloadPack(p.id, curriculum, user?.isSubscribed ?? false);
    questionsSavedAt = await api.offline.packSavedAt(p.id);
    notifyListeners();
  }

  Timer? _retry;
  bool _sending = false;

  void _connectionChanged() {
    _retry?.cancel();
    _retry = null;
    if (status == AuthStatus.signedIn) {
      if (offline) {
        _retry = Timer.periodic(
          const Duration(seconds: 20),
          (_) => catchUp().ignore(),
        );
      } else {
        catchUp().ignore();
      }
    }
    notifyListeners();
  }

  /// Sends saved answers, then refreshes the questions kept for offline use.
  Future<void> catchUp() async {
    if (_sending || status != AuthStatus.signedIn) return;
    _sending = true;
    try {
      if (offline || profiles.isEmpty) await _loadAccount();
      if (offline) return;
      var sent = 0;
      for (final p in profiles) {
        sent += await api.sendSaved(p.id);
      }
      final p = activeProfile;
      if (p == null) return;
      final paid = user?.isSubscribed ?? false;
      if (await api.offline.packIsOld(p.id, curriculum, paid) &&
          (!dataSaver || await onWifi())) {
        await api.downloadPack(p.id, curriculum, paid);
      }
      if (sent > 0) await refreshStats();
    } on ApiException {
      // still offline, or the server is busy: the answers stay and are sent later
    } finally {
      _sending = false;
      await _countUnsent();
      final p = activeProfile;
      final at = p == null ? null : await api.offline.packSavedAt(p.id);
      if (at != questionsSavedAt) {
        questionsSavedAt = at;
        notifyListeners();
      }
    }
  }

  Future<void> _countUnsent() async {
    var n = 0;
    for (final p in profiles) {
      n += (await api.offline.queue(p.id)).length;
    }
    if (n != unsent) {
      unsent = n;
      notifyListeners();
    }
  }

  AppUser? user;
  List<Profile> profiles = const [];
  Profile? activeProfile;

  /// Gamification numbers for the active profile (XP, streak, daily goal).
  LearnStats? stats;

  /// Which syllabus the active profile studies: 'ke-844' or 'ke-cbc'.
  String curriculum = 'ke-844';

  Future<void> start() async {
    dataSaver =
        (await SharedPreferences.getInstance()).getBool(_saverKey) ?? false;
    await api.client.loadTokens();
    if (!api.client.hasSession) {
      _set(AuthStatus.signedOut);
      return;
    }
    try {
      await _loadAccount();
      final savedId = int.tryParse(await _storage.read(_profileKey) ?? '');
      activeProfile = profiles.where((p) => p.id == savedId).firstOrNull;
      if (activeProfile != null) await _loadCurriculum();
      _set(AuthStatus.signedIn);
    } on ApiException catch (e) {
      if (e.isUnauthorized) {
        await signOut();
      } else {
        // Offline or server down: let the user in; screens show their own errors.
        _set(AuthStatus.signedIn);
      }
    }
  }

  Future<void> signIn(String email, String password) async {
    await api.login(email.trim().toLowerCase(), password);
    await _loadAccount();
    _set(AuthStatus.signedIn);
  }

  /// Creates the account and, when a class was picked, the learner's profile too.
  Future<void> register({
    required String email,
    required String username,
    required String password,
    required bool parent,
    String? learner,
    String? grade,
  }) async {
    await api.register(
      email.trim().toLowerCase(),
      username.trim(),
      password,
      accountType: parent ? 'parent' : 'student',
    );
    await _loadAccount();
    if (grade != null) {
      try {
        final name = (learner ?? username).trim();
        final profile = await api.saveProfile(
          fields: {
            'name': name.length > 50 ? name.substring(0, 50) : name,
            'grade': grade,
          },
        );
        profiles = [profile];
        await selectProfile(profile);
      } on ApiException {
        // The account is made; the profiles screen asks for the rest.
      }
    }
    _set(AuthStatus.signedIn);
  }

  Future<void> signOut() async {
    if (!offline) await catchUp();
    await api.offline.forget();
    await api.client.clearTokens();
    await _storage.delete(_profileKey);
    user = null;
    profiles = const [];
    activeProfile = null;
    stats = null;
    _set(AuthStatus.signedOut);
  }

  Future<void> refresh() async {
    await _loadAccount();
    if (activeProfile != null) {
      activeProfile = profiles
          .where((p) => p.id == activeProfile!.id)
          .firstOrNull;
    }
    notifyListeners();
  }

  Future<void> selectProfile(Profile? profile) async {
    activeProfile = profile;
    stats = null;
    if (profile == null) {
      await _storage.delete(_profileKey);
    } else {
      await _storage.write(_profileKey, '${profile.id}');
      await _loadCurriculum();
    }
    notifyListeners();
    catchUp().ignore();
  }

  Future<void> setCurriculum(String code) async {
    curriculum = code;
    if (activeProfile != null) {
      await _storage.write('curriculum_${activeProfile!.id}', code);
    }
    notifyListeners();
    catchUp().ignore();
  }

  Future<LearnStats?> refreshStats() async {
    final profile = activeProfile;
    if (profile == null) return null;
    stats = await api.learnStats(profile.id, curriculum);
    notifyListeners();
    return stats;
  }

  void updateStats(LearnStats s) {
    stats = s..keepHomeFrom(stats);
    notifyListeners();
    _countUnsent().ignore();
  }

  Future<void> _loadCurriculum() async {
    final profile = activeProfile!;
    final saved = await _storage.read('curriculum_${profile.id}');
    // Junior School grades follow CBC; everyone else starts on 8-4-4 and can switch.
    curriculum =
        saved ??
        (const {'Grade 7', 'Grade 8', 'Grade 9'}.contains(profile.grade)
            ? 'ke-cbc'
            : 'ke-844');
  }

  Future<void> _loadAccount() async {
    final results = await Future.wait([api.me(), api.profiles()]);
    user = results[0] as AppUser;
    profiles = results[1] as List<Profile>;
  }

  void _expired() {
    api.offline.forget().ignore();
    user = null;
    profiles = const [];
    activeProfile = null;
    _set(AuthStatus.signedOut);
  }

  void _set(AuthStatus s) {
    status = s;
    s == AuthStatus.signedIn ? _connectionChanged() : _retry?.cancel();
    notifyListeners();
  }
}
