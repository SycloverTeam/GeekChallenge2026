<?php
declare(strict_types=1);

header('Content-Type: text/plain; charset=utf-8');
echo 'PHP ' . PHP_VERSION . "\n";
echo 'worker=' . getmypid() . "\n";
