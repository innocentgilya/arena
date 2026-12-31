import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:go_router/go_router.dart';
import 'package:phosphor_flutter/phosphor_flutter.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../core/config.dart';
import '../core/models.dart';
import '../core/session.dart';
import '../core/theme.dart';
import '../widgets/brand.dart';
import '../widgets/common.dart';

/// Sign in and sign up share one screen; [register] picks the mode.
class AuthScreen extends StatefulWidget {
  const AuthScreen({super.key, required this.register});

  final bool register;

  @override
  State<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends State<AuthScreen> {
  final _form = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _username = TextEditingController();
  final _password = TextEditingController();
  final _child = TextEditingController();

  // Sign-up: who and which class first, then the account.
  int _step = 1;
  bool _parent = false;
  String? _grade;
  bool _busy = false;
  bool _hidePassword = true;
  String? _error;

  @override
  void dispose() {
    _email.dispose();
    _username.dispose();
    _password.dispose();
    _child.dispose();
    super.dispose();
  }

  @override
  void didUpdateWidget(AuthScreen old) {
    super.didUpdateWidget(old);
    if (old.register != widget.register) _error = null;
  }

  Future<void> _submit() async {
    if (!_form.currentState!.validate()) return;
    FocusScope.of(context).unfocus();
    setState(() {
      _busy = true;
      _error = null;
    });
    final session = context.read<Session>();
    try {
      if (widget.register) {
        await session.register(
          email: _email.text,
          username: _username.text,
          password: _password.text,
          parent: _parent,
          learner: _parent ? _child.text : null,
          grade: _grade,
        );
      } else {
        await session.signIn(_email.text, _password.text);
      }
      // The router redirects once the session is signed in.
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _open(String path) => launchUrl(
    Uri.parse('$apiBaseUrl/$path/'),
    mode: LaunchMode.externalApplication,
  );

  @override
  Widget build(BuildContext context) {
    final size = MediaQuery.sizeOf(context);
    final form = Form(
      key: _form,
      child: AutofillGroup(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: !widget.register
              ? _signIn()
              : _step == 1
              ? _who()
              : _details(),
        ),
      ),
    );
    final wide = size.width >= Breakpoints.expanded;
    return PopScope(
      // The back button goes to the first sign-up step before leaving.
      canPop: !(widget.register && _step == 2),
      onPopInvokedWithResult: (popped, _) {
        if (!popped) setState(() => _step = 1);
      },
      child: AnnotatedRegion<SystemUiOverlayStyle>(
        value: wide ? SystemUiOverlayStyle.dark : SystemUiOverlayStyle.light,
        child: Scaffold(
          backgroundColor: wide ? Colors.white : brandNavy,
          body: wide ? _wide(form) : _tall(form, size),
        ),
      ),
    );
  }

  /// Tablets on their side: the photo on the left, the form on the right.
  Widget _wide(Widget form) => Row(
    children: [
      const Expanded(
        flex: 10,
        child: _Photo(
          padding: EdgeInsets.all(40),
          child: Headline(
            'Practice\n{makes perfect}',
            size: 64,
            color: Colors.white,
          ),
        ),
      ),
      Expanded(
        flex: 11,
        child: SafeArea(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(32),
              child: CenteredBody(maxWidth: 480, child: form),
            ),
          ),
        ),
      ),
    ],
  );

  /// Phones and upright tablets: the photo on top, the form on a white sheet.
  Widget _tall(Widget form, Size size) {
    final tablet = size.width >= Breakpoints.medium;
    final photo = (size.height * (widget.register ? .24 : .34)).clamp(
      150.0,
      420.0,
    );
    return LayoutBuilder(
      builder: (context, box) => SingleChildScrollView(
        child: Stack(
          children: [
            SizedBox(
              height: photo + 24,
              width: double.infinity,
              child: _Photo(
                padding: const EdgeInsets.fromLTRB(24, 16, 24, 40),
                child: widget.register
                    ? null
                    : Headline(
                        'Practice {makes perfect}',
                        size: tablet ? 52 : 34,
                        color: Colors.white,
                      ),
              ),
            ),
            Container(
              margin: EdgeInsets.only(top: photo),
              width: double.infinity,
              constraints: BoxConstraints(
                minHeight: (box.maxHeight - photo).clamp(0, double.infinity),
              ),
              decoration: const BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
              ),
              child: SafeArea(
                top: false,
                child: Padding(
                  padding: EdgeInsets.fromLTRB(24, tablet ? 48 : 28, 24, 24),
                  child: Align(
                    alignment: Alignment.topCenter,
                    heightFactor: 1,
                    child: ConstrainedBox(
                      constraints: const BoxConstraints(maxWidth: 480),
                      child: form,
                    ),
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  // ------------------------------------------------------------ the forms

  List<Widget> _signIn() => [
    const Headline('Welcome [back]'),
    const SizedBox(height: 10),
    const Text(
      'Sign in to keep your streak going.',
      style: TextStyle(fontSize: 16, color: muted),
    ),
    const SizedBox(height: 24),
    _emailField(),
    const SizedBox(height: 14),
    _passwordField(),
    Align(
      alignment: Alignment.centerRight,
      child: TextButton(
        onPressed: () => _open('password/forgot'),
        child: const Text('Forgot your password?'),
      ),
    ),
    ..._errorText(),
    const SizedBox(height: 8),
    _button('Sign in', _submit),
    const SizedBox(height: 12),
    _swap('New here?', 'Create an account', '/register'),
  ];

  /// Step 1: who is signing up, and the class.
  List<Widget> _who() => [
    const Headline('Start [practising]'),
    const SizedBox(height: 22),
    SegmentedButton<bool>(
      showSelectedIcon: false,
      style: const ButtonStyle(
        minimumSize: WidgetStatePropertyAll(Size.fromHeight(50)),
      ),
      segments: const [
        ButtonSegment(value: false, label: Text('I am a student')),
        ButtonSegment(value: true, label: Text('I am a parent')),
      ],
      selected: {_parent},
      onSelectionChanged: (s) => setState(() => _parent = s.first),
    ),
    const SizedBox(height: 24),
    Text(
      _parent ? 'Which class is your child in?' : 'Which class are you in?',
      style: Theme.of(context).textTheme.titleMedium,
    ),
    const SizedBox(height: 12),
    Wrap(
      spacing: 10,
      runSpacing: 10,
      children: [
        for (final c in signUpClasses)
          ChoiceChip(
            label: Text(c),
            showCheckmark: false,
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 10),
            selected: _grade == c,
            onSelected: (on) => setState(() => _grade = on ? c : null),
          ),
      ],
    ),
    const SizedBox(height: 14),
    const Text(
      'Another class? Leave this blank and choose it later.',
      style: TextStyle(color: muted),
    ),
    const SizedBox(height: 24),
    _button('Continue', () => setState(() => _step = 2)),
    const SizedBox(height: 12),
    _swap('Have an account?', 'Sign in', '/login'),
  ];

  /// Step 2: the account itself.
  List<Widget> _details() => [
    Align(
      alignment: Alignment.centerLeft,
      child: TextButton.icon(
        style: TextButton.styleFrom(padding: const EdgeInsets.only(right: 12)),
        onPressed: _busy ? null : () => setState(() => _step = 1),
        icon: const Icon(PhosphorIconsBold.arrowLeft, size: 18),
        label: const Text('Back'),
      ),
    ),
    const Headline('Save your [progress]'),
    const SizedBox(height: 22),
    TextFormField(
      controller: _username,
      textCapitalization: TextCapitalization.words,
      textInputAction: TextInputAction.next,
      autofillHints: const [AutofillHints.name],
      decoration: const InputDecoration(labelText: 'Your name'),
      validator: _needed,
    ),
    const SizedBox(height: 14),
    if (_parent && _grade != null) ...[
      TextFormField(
        controller: _child,
        textCapitalization: TextCapitalization.words,
        textInputAction: TextInputAction.next,
        decoration: const InputDecoration(labelText: "Your child's name"),
        validator: _needed,
      ),
      const SizedBox(height: 14),
    ],
    _emailField(),
    const SizedBox(height: 14),
    _passwordField(),
    const SizedBox(height: 10),
    const _Agree(
      text: 'I accept the terms of use and privacy policy.',
      error: 'Please accept them to create an account',
    ),
    Wrap(
      children: [
        TextButton(
          onPressed: () => _open('terms'),
          child: const Text('Read the terms'),
        ),
        TextButton(
          onPressed: () => _open('privacy'),
          child: const Text('Read the privacy policy'),
        ),
      ],
    ),
    const _Agree(
      text:
          'I am 18 or older, or my parent or guardian agrees to this account.',
      error: 'If you are under 18, ask them first',
    ),
    ..._errorText(),
    const SizedBox(height: 16),
    _button('Create account', _submit),
    const SizedBox(height: 12),
    Text(
      'Free to start. No payment needed.${_parent ? " We'll email you a short progress report every Sunday. You can turn it off on the website." : ''}',
      textAlign: TextAlign.center,
      style: const TextStyle(color: muted),
    ),
  ];

  // ------------------------------------------------------------ the pieces

  static String? _needed(String? v) =>
      v != null && v.trim().isNotEmpty ? null : 'Required';

  Widget _emailField() => TextFormField(
    controller: _email,
    keyboardType: TextInputType.emailAddress,
    textInputAction: TextInputAction.next,
    autocorrect: false,
    autofillHints: const [AutofillHints.email],
    decoration: const InputDecoration(labelText: 'Email'),
    validator: (v) =>
        v != null && v.contains('@') ? null : 'Enter a valid email',
  );

  Widget _passwordField() => TextFormField(
    controller: _password,
    obscureText: _hidePassword,
    autofillHints: [
      widget.register ? AutofillHints.newPassword : AutofillHints.password,
    ],
    decoration: InputDecoration(
      labelText: 'Password',
      helperText: widget.register ? 'At least 8 characters' : null,
      suffixIcon: IconButton(
        tooltip: _hidePassword ? 'Show password' : 'Hide password',
        icon: Icon(
          _hidePassword
              ? PhosphorIconsRegular.eye
              : PhosphorIconsRegular.eyeSlash,
        ),
        onPressed: () => setState(() => _hidePassword = !_hidePassword),
      ),
    ),
    validator: (v) => v == null || v.isEmpty
        ? 'Required'
        : widget.register && v.length < 8
        ? 'Use at least 8 characters'
        : null,
    onFieldSubmitted: (_) => _submit(),
  );

  List<Widget> _errorText() => [
    if (_error != null)
      Container(
        margin: const EdgeInsets.only(top: 10),
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: const Color(0xFFFDECEC),
          borderRadius: BorderRadius.circular(8),
        ),
        child: Text(
          _error!,
          style: const TextStyle(color: errorRed, fontWeight: FontWeight.w700),
        ),
      ),
  ];

  Widget _button(String label, VoidCallback onPressed) => FilledButton(
    style: const ButtonStyle(
      minimumSize: WidgetStatePropertyAll(Size.fromHeight(56)),
    ),
    onPressed: _busy ? null : onPressed,
    child: _busy
        ? const SizedBox.square(
            dimension: 22,
            child: CircularProgressIndicator(strokeWidth: 2.5),
          )
        : Text(label),
  );

  Widget _swap(String question, String action, String path) => Wrap(
    alignment: WrapAlignment.center,
    crossAxisAlignment: WrapCrossAlignment.center,
    children: [
      Text(question, style: const TextStyle(color: muted)),
      TextButton(onPressed: () => context.go(path), child: Text(action)),
    ],
  );
}

/// The student photo under a navy shade, with the logo and an optional line.
class _Photo extends StatelessWidget {
  const _Photo({required this.padding, this.child});

  final EdgeInsets padding;
  final Widget? child;

  @override
  Widget build(BuildContext context) => Stack(
    fit: StackFit.expand,
    children: [
      Image.asset(
        'assets/images/student.jpg',
        fit: BoxFit.cover,
        alignment: const Alignment(-.2, -.35),
        excludeFromSemantics: true,
      ),
      const DecoratedBox(
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.bottomCenter,
            end: Alignment.topCenter,
            colors: [
              Color(0xF2101D4D),
              Color(0x99101D4D),
              Color(0x33101D4D),
              Color(0xD9101D4D),
            ],
            stops: [0, .35, .62, 1],
          ),
        ),
      ),
      SafeArea(
        bottom: false,
        child: Padding(
          padding: padding,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [const Logo(size: 28), if (child != null) child!],
          ),
        ),
      ),
    ],
  );
}

/// A box that must be ticked before the form can be sent.
class _Agree extends StatelessWidget {
  const _Agree({required this.text, required this.error});

  final String text;
  final String error;

  @override
  Widget build(BuildContext context) => FormField<bool>(
    initialValue: false,
    validator: (v) => v == true ? null : error,
    builder: (field) => CheckboxListTile(
      value: field.value,
      onChanged: field.didChange,
      controlAffinity: ListTileControlAffinity.leading,
      contentPadding: EdgeInsets.zero,
      title: Text(text, style: Theme.of(context).textTheme.bodyMedium),
      subtitle: field.hasError
          ? Text(
              field.errorText!,
              style: TextStyle(color: Theme.of(context).colorScheme.error),
            )
          : null,
    ),
  );
}
