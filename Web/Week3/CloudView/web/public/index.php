<?php
require __DIR__ . '/_lib.php';
require_login();

$username = current_user();
$url = isset($_GET['url']) ? $_GET['url'] : '';

if ($url === '') {
    $history = read_history($username);
    render_header('home');
    ?>
<div class="hero">
  <h1>Render an image from a URL</h1>
  <p>Paste an image link and CloudView will fetch and display it.</p>
</div>
<div class="card">
  <h2>Image URL</h2>
  <p class="sub">The platform fetches the URL server-side and streams the response.</p>
  <form method="get">
    <label>Image URL</label>
    <input type="url" name="url" placeholder="https://example.com/image.png" required>
    <button type="submit">Render</button>
  </form>
</div>
<div class="card">
  <h2>Render History</h2>
  <p class="sub">Recently fetched URLs.</p>
  <ul class="history">
    <?php foreach ($history as $h): ?>
      <li><span class="tag">›</span><?php echo htmlspecialchars($h); ?></li>
    <?php endforeach; ?>
  </ul>
</div>
    <?php
    render_footer();
    exit;
}

// ================= SSRF 入口 =================

$scheme = strtolower((string) parse_url($url, PHP_URL_SCHEME));
$host   = strtolower((string) parse_url($url, PHP_URL_HOST));

$blocked_schemes = array('file', 'dict', 'ftp', 'ftps', 'ldap', 'smb', 'expect', 'php');
if (in_array($scheme, $blocked_schemes, true)) {
    die('Forbidden scheme.');
}

$blocked_hosts = array('127.0.0.1', 'localhost', '0.0.0.0', '::1', '[::1]');
if (in_array($host, $blocked_hosts, true)) {
    die('Forbidden host.');
}

append_history($username, $url);

$ch = curl_init($url);
curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
curl_setopt($ch, CURLOPT_FOLLOWLOCATION, false);
curl_setopt($ch, CURLOPT_CONNECTTIMEOUT, 4);
curl_setopt($ch, CURLOPT_TIMEOUT, 6);
curl_setopt($ch, CURLOPT_USERAGENT, 'CloudView/1.0');
curl_setopt($ch, CURLOPT_HTTPHEADER, array('X-User: ' . $username));

$body = curl_exec($ch);
$info = curl_getinfo($ch);
$err  = curl_error($ch);
curl_close($ch);

if ($body === false) {
    die('Load failed: ' . htmlspecialchars($err));
}

$ctype = isset($info['content_type']) ? $info['content_type'] : '';
header('Content-Type: ' . ($ctype !== '' ? $ctype : 'text/plain; charset=utf-8'));
echo $body;
