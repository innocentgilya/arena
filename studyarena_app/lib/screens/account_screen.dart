import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';
import 'package:provider/provider.dart';

import '../core/session.dart';
import '../widgets/common.dart';
import '../widgets/profile_avatar.dart';
import '../widgets/brand.dart';

class AccountScreen extends StatelessWidget {
  const AccountScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final session = context.watch<Session>();
    final user = session.user;
    final profile = session.activeProfile;
    final sub = user?.subscription;
    final text = Theme.of(context).textTheme;

    return Scaffold(
      appBar: AppBar(title: const ScreenTitle('Account')),
      body: CenteredBody(
        maxWidth: 640,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            if (profile != null)
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Row(
                    children: [
                      ProfileAvatar(profile: profile, radius: 32),
                      const SizedBox(width: 16),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(profile.name, style: text.titleLarge),
                            Text(
                              [
                                profile.grade,
                                if (profile.school.isNotEmpty) profile.school,
                              ].join(' · '),
                            ),
                          ],
                        ),
                      ),
                      IconButton(
                        tooltip: 'Edit profile',
                        icon: const Icon(Icons.edit_outlined),
                        onPressed: () =>
                            context.push('/profiles/${profile.id}/edit'),
                      ),
                    ],
                  ),
                ),
              ),
            const SizedBox(height: 8),
            Card(
              child: Column(
                children: [
                  ListTile(
                    leading: const Icon(Icons.bookmarks_outlined),
                    title: const Text('My shelf'),
                    subtitle: const Text('Saved books'),
                    onTap: () => context.push('/shelf'),
                  ),
                  for (final (icon, name, path) in const [
                    (PhosphorIconsRegular.trophy, 'Trophies', '/trophies'),
                    (
                      PhosphorIconsRegular.flagBanner,
                      'Tournaments',
                      '/tournaments',
                    ),
                    (
                      PhosphorIconsRegular.chatsCircle,
                      'Community',
                      '/community',
                    ),
                  ])
                    ListTile(
                      leading: Icon(icon),
                      title: Text(name),
                      onTap: () => path == '/tournaments'
                          ? context.push(path)
                          : context.go(path),
                    ),
                  ListTile(
                    leading: const Icon(Icons.switch_account_outlined),
                    title: const Text('Switch profile'),
                    onTap: () => context.go('/profiles'),
                  ),
                  ListTile(
                    leading: const Icon(Icons.workspace_premium_outlined),
                    title: Text(
                      sub == null ? 'Free plan' : '${sub.plan.name} plan',
                    ),
                    subtitle: Text(
                      sub == null
                          ? 'See what a paid plan opens'
                          : 'Active until ${sub.validUntil.day}/${sub.validUntil.month}/${sub.validUntil.year}',
                    ),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: () => context.push('/plans'),
                  ),
                  ListTile(
                    leading: const Icon(Icons.mail_outline),
                    title: Text(user?.username ?? ''),
                    subtitle: Text(user?.email ?? ''),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 8),
            Card(
              child: ListTile(
                leading: const Icon(Icons.logout),
                title: const Text('Sign out'),
                onTap: session.signOut,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
