<?php
declare(strict_types=1);

mysqli_report(MYSQLI_REPORT_OFF);
try {
    $db = @new mysqli(
        getenv('DB_HOST') ?: '127.0.0.1',
        getenv('DB_USER') ?: 'reader',
        getenv('DB_PASS') ?: 'reader_pw_5f2c9a',
        getenv('DB_NAME') ?: 'syclover'
    );
    if ($db->connect_errno) {
        throw new RuntimeException('Database connection failed');
    }
    $db->set_charset('utf8mb4');
    // Revenge randomizes physical column names; inspect rows by position only.
    $result = $db->query('SELECT * FROM security');
    if (!$result || $result->num_rows !== 6) {
        throw new RuntimeException('Expected six initialized records');
    }
    $flag = '';
    $records = [];
    while ($row = $result->fetch_row()) {
        $records[] = $row;
        if (isset($row[0], $row[4]) && (int) $row[0] === 6) {
            $flag = (string) $row[4];
        }
    }
    $expected = getenv('FLAG');
    if ($flag === '' || ($expected !== false && !hash_equals($expected, $flag))) {
        throw new RuntimeException('Dynamic flag does not match the injected value');
    }
    if (in_array('--permissions', $argv, true)) {
        if ($db->query('DELETE FROM security WHERE 1=0') !== false || $db->errno !== 1142) {
            throw new RuntimeException('Reader must not have UPDATE permission');
        }
        if ($db->query('SELECT User FROM mysql.user LIMIT 0') !== false) {
            throw new RuntimeException('Reader must not read the mysql system database');
        }
    }
    $db->close();

    if (!in_array('--database-only', $argv, true)) {
        $context = stream_context_create(['http' => ['timeout' => 3]]);
        $body = @file_get_contents('http://127.0.0.1/?id=1', false, $context);
        if ($body === false || !str_contains($body, 'content="HIT"')) {
            throw new RuntimeException('HTTP query is not ready');
        }
    }
    fwrite(STDOUT, "PASS: database, records and dynamic flag\n");
    if (in_array('--show-flag', $argv, true)) {
        fwrite(STDOUT, 'FLAG=' . $flag . "\n");
    }
} catch (Throwable $error) {
    fwrite(STDERR, 'FAIL: ' . $error->getMessage() . "\n");
    exit(1);
}
