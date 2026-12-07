<?php

if ($_SERVER['REMOTE_ADDR'] !== '127.0.0.1' && $_SERVER['REMOTE_ADDR'] !== '::1') {
    http_response_code(403);
    die("Access Denied: Internal only.");
}

$flag = getenv('FLAG_PART1');
if ($flag === false || $flag === '') {
    
    http_response_code(500);
    die('FLAG_PART1 not configured');
}