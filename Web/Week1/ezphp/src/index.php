<?php
ob_start();
session_start();
highlight_file(__FILE__);

include("flag.php");

if (!isset($_GET['num'])) {
    exit;
}

$num = $_GET['num'];

if (!is_string($num)) {
    die("xiexie 不喜欢数组。");
}

if ($num == 411413) {
    die("这都无法做到吗!");
}

if (preg_match("/[a-z\\.]/i", $num)) {
    die("xiexie感觉你应该没办法了!!");
}

if (!strpos($num, "0")) {
    die("玉米说以防万一再试试这个!!!");
}

if (intval($num, 0) === 411413) {
    $_SESSION['ezphp_level1'] = true;
    header("Location: death.php");
    exit;
}

echo "<p>好像还差一点。</p>";
?>
