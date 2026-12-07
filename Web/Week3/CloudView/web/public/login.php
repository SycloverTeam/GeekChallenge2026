<?php
require __DIR__ . '/_lib.php';

if (current_user() !== null) {
    header('Location: /');
    exit;
}

$error = '';
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $username = trim($_POST['username'] ?? '');
    $password = $_POST['password'] ?? '';
    $users = load_users();
    if ($username !== '' && isset($users[$username]) && password_verify($password, $users[$username]['password'])) {
        session_regenerate_id(true);
        $_SESSION['username'] = $username;
        seed_history($username);
        header('Location: /');
        exit;
    }
    $error = 'Invalid username or password.';
}

render_header('login');
?>
<div class="hero">
  <h1>Sign in</h1>
  <p>Access your cloud rendering workspace.</p>
</div>
<div class="card">
  <?php if ($error): ?><div class="result err"><?php echo htmlspecialchars($error); ?></div><?php endif; ?>
  <form method="post">
    <label>Username</label>
    <input type="text" name="username" autocomplete="username" required>
    <label>Password</label>
    <input type="password" name="password" autocomplete="current-password" required>
    <button type="submit">Sign in</button>
  </form>
  <p class="sub" style="margin-top:16px;">No account? <a href="/register.php" style="color:var(--accent)">Register</a></p>
</div>
<?php render_footer(); ?>
