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
    if (strlen($username) < 3 || strlen($password) < 6) {
        $error = 'Username must be at least 3 chars, password at least 6.';
    } else {
        $users = load_users();
        if (isset($users[$username])) {
            $error = 'Username already taken.';
        } else {
            $creds = gen_credentials();
            $users[$username] = array(
                'password' => password_hash($password, PASSWORD_DEFAULT),
                'ak' => $creds['ak'],
                'sk' => $creds['sk'],
                'token' => $creds['token'],
            );
            save_users($users);
            seed_history($username);
            session_regenerate_id(true);
            $_SESSION['username'] = $username;
            header('Location: /');
            exit;
        }
    }
}

render_header('register');
?>
<div class="hero">
  <h1>Create account</h1>
  <p>Provision a cloud rendering workspace.</p>
</div>
<div class="card">
  <?php if ($error): ?><div class="result err"><?php echo htmlspecialchars($error); ?></div><?php endif; ?>
  <form method="post">
    <label>Username</label>
    <input type="text" name="username" autocomplete="username" required>
    <label>Password</label>
    <input type="password" name="password" autocomplete="new-password" required>
    <button type="submit">Register</button>
  </form>
  <p class="sub" style="margin-top:16px;">Already have an account? <a href="/login.php" style="color:var(--accent)">Sign in</a></p>
</div>
<?php render_footer(); ?>
