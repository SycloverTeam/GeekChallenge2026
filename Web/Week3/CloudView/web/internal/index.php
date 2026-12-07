<?php
header("Content-Type: text/html; charset=utf-8");
include('flag.php');

$a = $_POST['cmd'] ?? '';
if ($a === 'bigx') {
    echo $flag;
}

show_source(__FILE__);
