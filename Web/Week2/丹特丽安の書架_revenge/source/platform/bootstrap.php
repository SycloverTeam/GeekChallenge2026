<?php
declare(strict_types=1);

mysqli_report(MYSQLI_REPORT_OFF);
$socket = '/run/mysqld/mysqld.sock';
$password = getenv('DB_ROOT_PASS') ?: 'root_9d1e4b7a';
$db = null;

// First boot uses an empty root password; subsequent boots use the configured one.
for ($attempt = 0; $attempt < 90; $attempt++) {
    foreach (array_unique([$password, '']) as $candidate) {
        $connection = @new mysqli('localhost', 'root', $candidate, '', 0, $socket);
        if (!$connection->connect_errno) {
            $db = $connection;
            break 2;
        }
        unset($connection);
    }
    $pid = getenv('MYSQL_PID');
    if ($pid !== false && !is_dir('/proc/' . $pid)) {
        fwrite(STDERR, "[platform] ERROR: mysqld exited during startup; inspect the MySQL log above.\n");
        exit(1);
    }
    sleep(1);
}
if (!$db instanceof mysqli) {
    fwrite(STDERR, "[platform] ERROR: MySQL did not become ready.\n");
    exit(1);
}
$db->set_charset('utf8mb4');

function runSql(mysqli $db, string $sql): void
{
    if (!$db->query($sql)) {
        throw new RuntimeException('SQL initialization failed: ' . $db->errno);
    }
}

try {
    $quotedPassword = $db->real_escape_string($password);
    runSql($db, "ALTER USER 'root'@'localhost' IDENTIFIED WITH mysql_native_password BY '$quotedPassword'");

    $marker = '/var/lib/mysql/.dantalian-initialized';
    if (!is_file($marker)) {
        // Reset only our own schema if a previous initialization was interrupted.
        runSql($db, 'DROP DATABASE IF EXISTS syclover');
        runSql($db, 'CREATE DATABASE syclover CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci');
        runSql($db, "CREATE USER IF NOT EXISTS 'reader'@'%' IDENTIFIED WITH mysql_native_password BY 'reader_pw_5f2c9a'");
        runSql($db, "GRANT ALL PRIVILEGES ON syclover.* TO 'reader'@'%'");
        $sql = file_get_contents('/opt/dantalian/init.sql');
        if ($sql === false || !$db->multi_query($sql)) {
            throw new RuntimeException('Could not load the original initialization SQL');
        }
        do {
            $result = $db->store_result();
            if ($result instanceof mysqli_result) {
                $result->free();
            }
            if (!$db->more_results()) {
                break;
            }
            if (!$db->next_result()) {
                throw new RuntimeException('Initialization SQL failed: ' . $db->errno);
            }
        } while (true);
        if (file_put_contents($marker, "initialized\n") === false) {
            throw new RuntimeException('Could not record initialization completion');
        }
    }

    runSql($db, "REVOKE ALL PRIVILEGES, GRANT OPTION FROM 'reader'@'%'");
    runSql($db, "GRANT SELECT ON syclover.* TO 'reader'@'%'");
    runSql($db, 'FLUSH PRIVILEGES');
    fwrite(STDOUT, "[platform] Original schema initialized; reader is SELECT-only.\n");
    $db->close();
} catch (Throwable $error) {
    fwrite(STDERR, '[platform] ERROR: ' . $error->getMessage() . "\n");
    exit(1);
}
