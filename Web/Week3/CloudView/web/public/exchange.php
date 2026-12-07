<?php
require __DIR__ . '/_lib.php';
require_login();

$username = current_user();
$users = load_users();
$me = isset($users[$username]) ? $users[$username] : null;

$ok = false;
$error = '';
if ($_SERVER['REQUEST_METHOD'] === 'POST' && $me !== null) {
    $ak = $_POST['access_key'] ?? '';
    $sk = $_POST['secret_key'] ?? '';
    $token = $_POST['session_token'] ?? '';
    if ($ak === $me['ak'] && $sk === $me['sk'] && $token === $me['token']) {
        $ok = true;
    } else {
        $error = 'Invalid credentials for the current account.';
    }
}

render_header('exchange');
?>
<div class="hero">
  <h1>Credential Exchange</h1>
  <p>Redeem temporary instance credentials to retrieve the flag.</p>
</div>
<div class="card">
  <h2>Temporary Credentials</h2>
  <p class="sub">Paste the AccessKeyId / AccessKeySecret / SecurityToken issued to your instance.</p>
  <form method="post">
    <label>AccessKeyId</label>
    <input type="text" name="access_key" placeholder="LTAI..." required>
    <label>AccessKeySecret</label>
    <input type="text" name="secret_key" placeholder="..." required>
    <label>SecurityToken</label>
    <input type="text" name="session_token" placeholder="..." required>
    <button type="submit">Redeem</button>
  </form>
</div>
<?php if ($ok): ?>
  <div class="card">
    <h2>Redeemed</h2>
    <div class="result ok">Flag segment 2: <?php echo htmlspecialchars(getenv('FLAG_PART2') ?: ''); ?></div>
  </div>
<?php elseif ($error !== ''): ?>
  <div class="card">
    <div class="result err"><?php echo htmlspecialchars($error); ?></div>
  </div>
<?php endif; ?>
<?php render_footer(); ?>
