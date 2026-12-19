import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';
import 'package:provider/provider.dart';

import '../core/session.dart';
import '../core/theme.dart';
import 'profile_avatar.dart';

class _Destination {
  const _Destination(
    this.path,
    this.label,
    this.icon,
    this.selectedIcon, {
    this.onPhone = true,
  });

  final String path;
  final String label;
  final IconData icon;
  final IconData selectedIcon;

  /// Phones have room for five tabs; Exams and Trophies open from Compete.
  final bool onPhone;
}

const _destinations = [
  _Destination(
    '/home',
    'Home',
    PhosphorIconsRegular.house,
    PhosphorIconsFill.house,
  ),
  _Destination(
    '/learn',
    'Learn',
    PhosphorIconsRegular.path,
    PhosphorIconsFill.path,
  ),
  _Destination(
    '/exams',
    'Exams',
    PhosphorIconsRegular.exam,
    PhosphorIconsFill.exam,
    onPhone: false,
  ),
  _Destination(
    '/compete',
    'Compete',
    PhosphorIconsRegular.ranking,
    PhosphorIconsFill.ranking,
  ),
  _Destination(
    '/trophies',
    'Trophies',
    PhosphorIconsRegular.trophy,
    PhosphorIconsFill.trophy,
    onPhone: false,
  ),
  _Destination(
    '/library',
    'Library',
    PhosphorIconsRegular.books,
    PhosphorIconsFill.books,
  ),
  _Destination(
    '/community',
    'Community',
    PhosphorIconsRegular.chatsCircle,
    PhosphorIconsFill.chatsCircle,
  ),
];

/// Bottom navigation on phones, a navigation rail on tablets and the web.
class AdaptiveShell extends StatelessWidget {
  const AdaptiveShell({super.key, required this.location, required this.child});

  final String location;
  final Widget child;

  static final _phone = _destinations.where((d) => d.onPhone).toList();

  int _indexIn(List<_Destination> list) {
    var path = location;
    // On phones, Exams and Trophies live under Compete.
    if (list == _phone &&
        (path.startsWith('/exams') || path.startsWith('/trophies'))) {
      path = '/compete';
    }
    final i = list.indexWhere((d) => path.startsWith(d.path));
    return i < 0 ? 0 : i;
  }

  @override
  Widget build(BuildContext context) {
    final width = MediaQuery.sizeOf(context).width;

    if (width < Breakpoints.medium) {
      return Scaffold(
        body: child,
        bottomNavigationBar: NavigationBar(
          selectedIndex: _indexIn(_phone),
          onDestinationSelected: (i) => context.go(_phone[i].path),
          destinations: [
            for (final d in _phone)
              NavigationDestination(
                icon: Icon(d.icon),
                selectedIcon: Icon(d.selectedIcon),
                label: d.label,
              ),
          ],
        ),
      );
    }

    final profile = context.watch<Session>().activeProfile;
    // A slim, icon-only rail on tablets and wide screens; names appear on hover / long-press.
    return Scaffold(
      body: Row(
        children: [
          NavigationRail(
            selectedIndex: _indexIn(_destinations),
            onDestinationSelected: (i) => context.go(_destinations[i].path),
            labelType: NavigationRailLabelType.none,
            leading: const SizedBox(height: 12),
            trailing: profile == null
                ? null
                : Expanded(
                    child: Align(
                      alignment: Alignment.bottomCenter,
                      child: Padding(
                        padding: const EdgeInsets.only(bottom: 16),
                        child: Tooltip(
                          message: 'Account',
                          child: InkWell(
                            customBorder: const CircleBorder(),
                            onTap: () => context.push('/account'),
                            child: ProfileAvatar(profile: profile, radius: 17),
                          ),
                        ),
                      ),
                    ),
                  ),
            destinations: [
              for (final d in _destinations)
                NavigationRailDestination(
                  icon: Tooltip(
                    message: d.label,
                    preferBelow: false,
                    child: Icon(d.icon),
                  ),
                  selectedIcon: Tooltip(
                    message: d.label,
                    preferBelow: false,
                    child: Icon(d.selectedIcon),
                  ),
                  label: Text(d.label),
                ),
            ],
          ),
          Expanded(child: child),
        ],
      ),
    );
  }
}
