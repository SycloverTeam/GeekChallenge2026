<?php
declare(strict_types=1);

/**
 * 首次启动初始化数据库（入口脚本会调用一次）。
 * 管理员密码是随机生成的：玩家必须走"密码重置"那条路才能进来。
 */

require __DIR__ . '/vendor/autoload.php';

const DB_FILE = __DIR__ . '/data/app.db';

if (file_exists(DB_FILE)) {
    exit(0);
}

@mkdir(dirname(DB_FILE), 0777, true);

$pdo = new PDO('sqlite:' . DB_FILE);
$pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
$pdo->exec('PRAGMA journal_mode = WAL');

$pdo->exec(
    'CREATE TABLE users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT NOT NULL UNIQUE,
        password TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT "user",
        api_key TEXT NOT NULL,
        created_at TEXT NOT NULL
    )'
);

$pdo->exec(
    'CREATE TABLE reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        owner INTEGER NOT NULL,
        filename TEXT NOT NULL,
        created_at TEXT NOT NULL
    )'
);

$adminPassword = bin2hex(random_bytes(16));
$stmt = $pdo->prepare('INSERT INTO users (email, password, role, api_key, created_at) VALUES (?, ?, ?, ?, ?)');
$stmt->execute([
    'admin@account.local',
    password_hash($adminPassword, PASSWORD_DEFAULT),
    'admin',
    'sk_' . bin2hex(random_bytes(16)),
    date('c'),
]);

// 顺手放一个普通账号，方便玩家先玩起来
$stmt->execute([
    'guest@account.local',
    password_hash('guest', PASSWORD_DEFAULT),
    'user',
    'sk_' . bin2hex(random_bytes(16)),
    date('c'),
]);

chmod(DB_FILE, 0666);
@chmod(dirname(DB_FILE), 0777);

echo "database initialized\n";
