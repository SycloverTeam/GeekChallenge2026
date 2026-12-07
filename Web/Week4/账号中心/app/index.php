<?php
declare(strict_types=1);

/**
 * 账号中心 —— 单入口。
 *
 * 说明：本文件只做业务，不做安全加固。几处"设计"是题目的一部分，
 * 出题人自查时请看 WP.md。
 */

require __DIR__ . '/vendor/autoload.php';

const DB_FILE = __DIR__ . '/data/app.db';
const REPORT_DIR = __DIR__ . '/storage/reports';
const EXPORT_PAD = 'EXPORT-V1';

// ---------------------------------------------------------------------------
// 顺手按当前时间播种（"够用就行"的那种写法）
// ---------------------------------------------------------------------------
mt_srand((int) time());

header('X-Worker: ' . getmypid());
header('X-Powered-By: PHP/7.4.33');

session_start();

// ---------------------------------------------------------------------------
// 小工具
// ---------------------------------------------------------------------------
function db(): PDO
{
    static $pdo = null;
    if ($pdo === null) {
        $pdo = new PDO('sqlite:' . DB_FILE);
        $pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
        $pdo->setAttribute(PDO::ATTR_DEFAULT_FETCH_MODE, PDO::FETCH_ASSOC);
    }
    return $pdo;
}

function esc(string $value): string
{
    return htmlspecialchars($value, ENT_QUOTES, 'UTF-8');
}

function layout(string $title, string $body): string
{
    $nav = is_array(me())
        ? '<a href="/profile">我的账号</a> · <a href="/admin">管理台</a> · <a href="/logout">退出</a>'
        : '<a href="/">登录 / 注册</a>';

    return '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        . '<meta name="viewport" content="width=device-width,initial-scale=1">'
        . '<title>' . esc($title) . '</title>'
        . '<link rel="stylesheet" href="/assets/style.css"></head><body>'
        . '<main class="card"><p class="brand">ACCOUNT CENTER</p><p class="dim">' . $nav . '</p>'
        . '<h1>' . esc($title) . '</h1>' . $body
        . '</main></body></html>';
}

function page(string $title, string $body, int $code = 200): never
{
    http_response_code($code);
    header('Content-Type: text/html; charset=utf-8');
    echo layout($title, $body);
    exit;
}

function js(mixed $data, int $code = 200): never
{
    http_response_code($code);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode($data, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
    exit;
}

function me(): ?array
{
    if (empty($_SESSION['uid'])) {
        return null;
    }
    $stmt = db()->prepare('SELECT id, email, role, api_key FROM users WHERE id = ?');
    $stmt->execute([(int) $_SESSION['uid']]);
    $row = $stmt->fetch();
    return $row ?: null;
}

function findUser(string $email): ?array
{
    $stmt = db()->prepare('SELECT id, email, role, api_key FROM users WHERE email = ?');
    $stmt->execute([$email]);
    $row = $stmt->fetch();
    return $row ?: null;
}

function alert(string $message, string $kind = 'bad'): string
{
    return '<p class="msg ' . $kind . '">' . esc($message) . '</p>';
}

// ---------------------------------------------------------------------------
// 路由
// ---------------------------------------------------------------------------
$path = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/';
$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';

switch (true) {

    // ------------------------------------------------------------------ 首页
    case $method === 'GET' && $path === '/':
        $login = '<form method="post" action="/login">'
            . '<input name="email" placeholder="邮箱" required>'
            . '<input name="password" type="password" placeholder="密码" required>'
            . '<button type="submit">登录</button></form>';
        $register = '<form method="post" action="/register">'
            . '<input name="email" placeholder="邮箱" required>'
            . '<input name="password" type="password" placeholder="密码" required>'
            . '<button type="submit">注册</button></form>';
        $forgot = '<form method="post" action="/forgot">'
            . '<input name="email" placeholder="要重置的邮箱" required>'
            . '<button type="submit">发送重置码</button></form>';

        page('账号中心', '<p class="dim">一个很普通的账号中心。</p>'
            . '<h2>登录</h2>' . $login
            . '<h2>注册</h2>' . $register
            . '<h2>忘记密码</h2>' . $forgot);

    // -------------------------------------------------------------- 注册/登录
    case $method === 'POST' && $path === '/register':
        $email = trim((string) ($_POST['email'] ?? ''));
        $password = (string) ($_POST['password'] ?? '');
        if ($email === '' || $password === '') {
            page('注册', alert('邮箱和密码都要填。'), 400);
        }
        if (findUser($email) !== null) {
            page('注册', alert('这个邮箱已经注册过了。'), 400);
        }
        $stmt = db()->prepare('INSERT INTO users (email, password, role, api_key, created_at) VALUES (?, ?, ?, ?, ?)');
        $stmt->execute([$email, password_hash($password, PASSWORD_DEFAULT), 'user', 'sk_' . bin2hex(random_bytes(16)), date('c')]);
        page('注册成功', '<p>注册成功，去登录吧。</p><p><a href="/">返回</a></p>');

    case $method === 'POST' && $path === '/login':
        $email = trim((string) ($_POST['email'] ?? ''));
        $password = (string) ($_POST['password'] ?? '');
        $stmt = db()->prepare('SELECT id, password FROM users WHERE email = ?');
        $stmt->execute([$email]);
        $row = $stmt->fetch();
        if (!$row || !password_verify($password, (string) $row['password'])) {
            page('登录', alert('邮箱或密码不对。'), 401);
        }
        $_SESSION['uid'] = (int) $row['id'];
        header('Location: /profile', true, 302);
        exit;

    case $method === 'GET' && $path === '/logout':
        session_destroy();
        header('Location: /', true, 302);
        exit;

    // ------------------------------------------------------------------ 我的账号
    case $method === 'GET' && $path === '/profile':
        $user = me();
        if ($user === null) {
            page('我的账号', alert('请先登录。'), 401);
        }
        $masked = substr($user['api_key'], 0, 3) . str_repeat('*', 28) . substr($user['api_key'], -4);
        page('我的账号', '<p>邮箱：' . esc($user['email']) . '</p>'
            . '<p>角色：' . esc($user['role']) . '</p>'
            . '<p>API Key：<code>' . esc($masked) . '</code></p>'
            . '<h2>数据导出</h2>'
            . '<p class="dim">导出的快照会带上你的完整 API Key，请勿外传。</p>'
            . '<form method="get" action="/export">'
            . '<input name="prefix" placeholder="导出的过滤前缀（可选）">'
            . '<button type="submit">导出我的数据</button></form>');

    // ------------------------------------------------------------------ 压缩导出
    case $method === 'GET' && $path === '/export':
        $user = me();
        if ($user === null) {
            js(['error' => 'login required'], 401);
        }
        $prefix = (string) ($_GET['prefix'] ?? '');
        $blob = gzcompress(EXPORT_PAD . $user['api_key'] . $prefix, 6);
        header('Content-Type: application/gzip');
        header('Content-Length: ' . strlen($blob));
        echo $blob;
        exit;

    // ------------------------------------------------------------------ 随机数
    case $method === 'GET' && $path === '/api/nonce':
        $key = (string) ($_SERVER['HTTP_X_API_KEY'] ?? '');
        if ($key === '') {
            js(['error' => 'missing api key'], 401);
        }
        $stmt = db()->prepare('SELECT id FROM users WHERE api_key = ?');
        $stmt->execute([$key]);
        if ($stmt->fetch() === false) {
            js(['error' => 'invalid api key'], 401);
        }
        js(['nonce' => mt_rand(), 'worker' => getmypid()]);

    // ------------------------------------------------------------------ 忘记密码
    case $method === 'POST' && $path === '/forgot':
        $email = trim((string) ($_POST['email'] ?? ''));
        $user = findUser($email);
        if ($user !== null) {
            mt_srand((int) time());
            mt_rand();                                   // 第一个输出给别处用
            $code = substr(md5((string) mt_rand()), 0, 16);
            apcu_store('reset:' . $email, $code, 1800);
        }
        page('重置密码', '<p>如果该邮箱存在，重置码已经生成。</p>'
            . '<form method="post" action="/reset">'
            . '<input name="email" placeholder="邮箱" required>'
            . '<input name="code" placeholder="重置码" required>'
            . '<input name="password" type="password" placeholder="新密码" required>'
            . '<button type="submit">重置</button></form>');

    case $method === 'POST' && $path === '/reset':
        $email = trim((string) ($_POST['email'] ?? ''));
        $code = (string) ($_POST['code'] ?? '');
        $password = (string) ($_POST['password'] ?? '');
        $want = apcu_fetch('reset:' . $email);
        if ($want === false || !hash_equals((string) $want, $code)) {
            page('重置密码', alert('重置码无效或已经过期。'), 400);
        }
        $stmt = db()->prepare('UPDATE users SET password = ? WHERE email = ?');
        $stmt->execute([password_hash($password, PASSWORD_DEFAULT), $email]);
        apcu_delete('reset:' . $email);
        page('重置成功', '<p>密码已更新，去登录吧。</p><p><a href="/">返回</a></p>');

    // ------------------------------------------------------------------ 管理台
    case $method === 'GET' && $path === '/admin':
        $user = me();
        if ($user === null || $user['role'] !== 'admin') {
            page('管理台', alert('需要管理员会话。'), 403);
        }
        page('管理台', '<p class="dim">站长专用。</p>'
            . '<h2>公告模板预览</h2>'
            . '<form method="post" action="/admin/template">'
            . '<textarea name="tpl" placeholder="在这里编辑公告模板">欢迎来到账号中心，{{ 7 * 6 }}</textarea>'
            . '<button type="submit">预览</button></form>'
            . '<h2>导出报表</h2>'
            . '<form method="post" action="/admin/report">'
            . '<input name="filename" placeholder="文件名，例如 report.csv" value="report.csv">'
            . '<textarea name="note" placeholder="备注（会原样写进导出文件）"></textarea>'
            . '<button type="submit">导出</button></form>');

    case $method === 'POST' && $path === '/admin/template':
        $user = me();
        if ($user === null || $user['role'] !== 'admin') {
            page('管理台', alert('需要管理员会话。'), 403);
        }
        $source = (string) ($_POST['tpl'] ?? '');
        $source = str_replace('_', '', $source);
        $twig = new \Twig\Environment(new \Twig\Loader\ArrayLoader([]));
        try {
            $out = $twig->createTemplate($source)->render([]);
        } catch (\Throwable $e) {
            page('模板预览', alert('渲染失败：' . $e->getMessage()), 500);
        }
        page('模板预览', '<pre class="out">' . esc($out) . '</pre>'
            . '<p><a href="/admin">返回</a></p>');

    case $method === 'POST' && $path === '/admin/report':
        $user = me();
        if ($user === null || $user['role'] !== 'admin') {
            page('管理台', alert('需要管理员会话。'), 403);
        }
        $filename = (string) ($_POST['filename'] ?? 'report.csv');
        $note = (string) ($_POST['note'] ?? '');
        $safe = preg_replace('#\.\./#', '', $filename);
        $target = REPORT_DIR . '/' . $safe;
        if (@file_put_contents($target, $note) === false) {
            page('导出报表', alert('导出失败：目标位置不可写。'), 500);
        }
        @chmod($target, 0777);
        $stmt = db()->prepare('INSERT INTO reports (owner, filename, created_at) VALUES (?, ?, ?)');
        $stmt->execute([(int) $user['id'], $safe, date('c')]);
        page('导出报表', '<p>已保存到：<code>' . esc($target) . '</code></p>'
            . '<p class="dim">' . strlen($note) . ' 字节</p>');

    // ------------------------------------------------------------------ 诱饵
    case $path === '/console/login/LoginForm.jsp':
        header('X-Weblogic-Version: 12.2.1.3');
        page('404 Not Found', '<p>Not Found</p>', 404);

    case $path === '/openapi.json':
        js([
            'openapi' => '3.0.1',
            'info' => ['title' => 'Account Center API', 'version' => '2.1.0'],
            'paths' => [
                '/api/v2/admin/flag' => ['get' => ['summary' => 'Read the flag (admin only)']],
                '/api/v2/debug/sql' => ['post' => ['summary' => 'Run a SQL statement (deprecated)']],
                '/api/v2/session' => ['get' => ['summary' => 'Dump current session']],
            ],
        ]);

    // ------------------------------------------------------------------ 兜底
    default:
        js(['status' => 'ok']);
}
