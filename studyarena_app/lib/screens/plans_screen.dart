import 'package:flutter/material.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';
import 'package:provider/provider.dart';

import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/brand.dart';
import '../widgets/common.dart';

/// The learner's plan and what it opens.
///
/// Plans are sold only on the website. Apple and Google do not let an app sell them
/// another way, name a price, or point to where they are sold, so this screen must
/// not do any of those. Renewal emails carry the link instead.
class PlansScreen extends StatelessWidget {
  const PlansScreen({super.key});

  static const _free = [
    'Level 1 of every topic',
    'Every level of one topic you choose',
    'Weekly challenges and tournaments',
    'The monthly exam, with your score',
  ];
  static const _paid = [
    'Every level of every topic',
    'Monthly exam answers and topics to fix',
    'Tests you build yourself',
    'Books and past papers',
  ];

  @override
  Widget build(BuildContext context) {
    final user = context.watch<Session>().user;
    final sub = user?.subscription;
    final ended = user?.renewal.expired ?? false;
    final text = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: const ScreenTitle('Your plan')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: CenteredBody(
          maxWidth: 560,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Card(
                color: brandNavy,
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        (sub == null ? 'Free plan' : '${sub.plan.name} plan')
                            .toUpperCase(),
                        style: displayStyle(34, color: Colors.white),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        sub != null
                            ? 'Active until ${longDate(sub.validUntil)}'
                            : ended
                            ? 'Your ${user!.renewal.plan} plan has ended. Your progress is saved.'
                            : 'Yours for as long as you like.',
                        style: const TextStyle(color: onNavy, fontSize: 16),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 20),
              Text('What you have', style: text.titleMedium),
              const SizedBox(height: 8),
              for (final f in sub == null ? _free : _paid) _row(f, true),
              if (sub == null) ...[
                const SizedBox(height: 20),
                Text('Only on a paid plan', style: text.titleMedium),
                const SizedBox(height: 8),
                for (final f in _paid) _row(f, false),
              ],
              const SizedBox(height: 24),
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: blueWash,
                  borderRadius: BorderRadius.circular(12),
                ),
                child: const Text(
                  'You can\'t buy or renew a plan in the app. '
                  'Questions about your plan? Write to info@studyarena.co.ke.',
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  static Widget _row(String label, bool have) => Padding(
    padding: const EdgeInsets.symmetric(vertical: 6),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(
          have
              ? PhosphorIconsFill.checkCircle
              : PhosphorIconsRegular.lockSimple,
          color: have ? successGreen : muted,
          size: 22,
        ),
        const SizedBox(width: 12),
        Expanded(child: Text(label)),
      ],
    ),
  );
}

const _months = [
  'January', 'February', 'March', 'April', 'May', 'June', 'July', //
  'August', 'September', 'October', 'November', 'December',
];

String longDate(DateTime d) => '${d.day} ${_months[d.month - 1]} ${d.year}';
