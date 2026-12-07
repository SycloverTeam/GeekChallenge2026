<?php
/**
 * CloudView 公共库：用户数据 / 凭证 / session / 导航渲染
 */
if (session_status() === PHP_SESSION_NONE) {
    session_start();
}
error_reporting(0);

define('DATA_DIR', '/var/www/data');
define('USERS_FILE', DATA_DIR . '/users.json');

// ---------- 用户数据 ----------

function load_users() {
    if (!is_file(USERS_FILE)) return array();
    $d = json_decode((string) file_get_contents(USERS_FILE), true);
    return is_array($d) ? $d : array();
}

function save_users($users) {
    if (!is_dir(DATA_DIR)) mkdir(DATA_DIR, 0775, true);
    file_put_contents(USERS_FILE, json_encode($users, JSON_PRETTY_PRINT), LOCK_EX);
}

function current_user() {
    return isset($_SESSION['username']) ? $_SESSION['username'] : null;
}

function require_login() {
    if (current_user() === null) {
        header('Location: /login.php');
        exit;
    }
}

// ---------- 凭证 ----------

function random_hex($n) {
    return bin2hex(random_bytes($n));
}

function gen_credentials() {
    return array(
        'ak' => 'LTAI' . random_hex(12),
        'sk' => random_hex(32),
        'token' => random_hex(32),
    );
}

// ---------- 历史记录 ----------

function history_file($username) {
    return DATA_DIR . '/history_' . $username . '.txt';
}

function seed_history($username) {
    $f = history_file($username);
    if (!is_file($f)) {
        $seed = "http://metadata:1338/latest/meta-data/ram/security-credentials/\nhttp://127.0.0.1:80\n";
        file_put_contents($f, $seed, LOCK_EX);
    }
}

function read_history($username) {
    $f = history_file($username);
    if (!is_file($f)) return array();
    return file($f, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES);
}

function append_history($username, $url) {
    $f = history_file($username);
    @file_put_contents($f, $url . "\n", FILE_APPEND | LOCK_EX);
}

// ---------- 渲染 ----------

function render_header($active = '') {
    $u = current_user();
    $home = ($active === 'home') ? ' active' : '';
    $cred = ($active === 'exchange') ? ' active' : '';
    $login = ($active === 'login') ? ' active' : '';
    $reg = ($active === 'register') ? ' active' : '';
    ?>
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CloudView</title>
<link rel="stylesheet" href="/style.css">
</head>
<body>
<header class="site-header">
  <nav class="nav">
    <span class="brand"><span class="logo">C</span> CloudView</span>
    <span class="nav-links">
      <?php if ($u !== null): ?>
        <a href="/"<?php echo $home; ?>>Home</a>
        <a href="/exchange.php"<?php echo $cred; ?>>Credential Exchange</a>
        <a href="/logout.php" title="<?php echo htmlspecialchars($u); ?>"><?php echo htmlspecialchars($u); ?> · Logout</a>
      <?php else: ?>
        <a href="/login.php"<?php echo $login; ?>>Login</a>
        <a href="/register.php"<?php echo $reg; ?>>Register</a>
      <?php endif; ?>
    </span>
  </nav>
</header>
<div class="container">
    <?php
}

function render_footer() {
    ?>
</div>
<footer class="site-footer">
  <p>CloudView · cloud image rendering service · <code>runs with instance roles</code></p>
</footer>
</body>
</html>
    <?php
}
