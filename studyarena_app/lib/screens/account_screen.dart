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
                          ? 'See what it includes'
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
            const DataCard(),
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

/// The Data saver switch, and the questions kept for practising offline.
class DataCard extends StatefulWidget {
  const DataCard({super.key});

  @override
  State<DataCard> createState() => _DataCardState();
}

class _DataCardState extends State<DataCard> {
  bool _busy = false;

  Future<void> _download() async {
    setState(() => _busy = true);
    try {
      await context.read<Session>().downloadQuestions();
    } catch (e) {
      if (mounted) showError(context, e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final session = context.watch<Session>();
    final at = session.questionsSavedAt;
    return Card(
      child: Column(
        children: [
          SwitchListTile(
            secondary: const Icon(PhosphorIconsRegular.leaf),
            title: const Text('Data saver'),
            subtitle: const Text(
              'Smaller book pages. Offline questions download on Wi-Fi only.',
            ),
            value: session.dataSaver,
            onChanged: session.setDataSaver,
          ),
          if (session.activeProfile != null)
            ListTile(
              leading: const Icon(PhosphorIconsRegular.downloadSimple),
              title: const Text('Offline questions'),
              subtitle: Text(
                at == null || at.year < 2020
                    ? 'Not on this phone yet'
                    : 'Saved on ${at.day}/${at.month}/${at.year}',
              ),
              trailing: _busy
                  ? const SizedBox.square(
                      dimension: 24,
                      child: CircularProgressIndicator(strokeWidth: 2.5),
                    )
                  : TextButton(
                      onPressed: _download,
                      child: Text(at == null ? 'Download' : 'Update'),
                    ),
            ),
        ],
      ),
    );
  }
}
